"""Independent benchmark: compare this package with QuantLib on the synthetic data.

QuantLib is not a project dependency. Run:  uv run --with QuantLib python validation/quantlib_check.py
"""
import csv
import sys
from datetime import date
from pathlib import Path

import QuantLib as ql

from fixed_income.bond import Bond
from fixed_income.curve import INTERPOLATIONS, bootstrap, dated_flows
from fixed_income.dated_bond import DAY_COUNTS, DatedBond
from fixed_income.risk import curve_risk, street_flows, yield_risk, z_spread

DATA = Path(__file__).parents[1] / "data"
SETTLE = date(2026, 12, 21)
FREQ = {1: ql.Annual, 2: ql.Semiannual, 4: ql.Quarterly, 12: ql.Monthly}
worst: dict[str, tuple[float, str]] = {}


def qd(d: date) -> ql.Date:
    return ql.Date(d.day, d.month, d.year)


def compare(measure: str, ours: float, theirs: float, case: str) -> None:
    diff = abs(ours - theirs)
    if diff >= worst.get(measure, (-1.0, ""))[0]:
        worst[measure] = (diff, case)


def ql_bond(rate: float, maturity: date, frequency: int, day_count: str) -> tuple[ql.FixedRateBond, ql.DayCounter]:
    """Return the QuantLib bond (face 100) and the ACT/ACT-ICMA counter used for its yield."""
    period = ql.Period(12 // frequency, ql.Months)
    # Issue well before settlement, on a coupon date, so no stub period arises.
    eom = ql.Date.isEndOfMonth(qd(maturity))
    issue = ql.NullCalendar().advance(qd(maturity), ql.Period(-12 * 12, ql.Months), ql.Unadjusted, eom)
    schedule = ql.Schedule(issue, qd(maturity), period, ql.NullCalendar(), ql.Unadjusted, ql.Unadjusted,
                           ql.DateGeneration.Backward, eom)
    icma = ql.ActualActual(ql.ActualActual.ISMA, schedule)
    counter = {"ACT/ACT-ICMA": icma, "ACT/365F": ql.Actual365Fixed(), "ACT/360": ql.Actual360(),
               "30/360": ql.Thirty360(ql.Thirty360.BondBasis)}[day_count]
    return ql.FixedRateBond(0, 100.0, schedule, [rate], counter), icma


ql.Settings.instance().evaluationDate = qd(SETTLE)

for maturity in (date(2031, 3, 15), date(2030, 8, 31), date(2029, 2, 28), date(2035, 5, 25)):
    for frequency in FREQ:
        for day_count in DAY_COUNTS:
            for y in (-0.005, 0.02, 0.04, 0.09):
                case = f"{maturity} freq {frequency} {day_count} yield {y:.1%}"
                ours = DatedBond(100, 0.03, maturity, frequency, day_count)
                bond, icma = ql_bond(0.03, maturity, frequency, day_count)
                rate = ql.InterestRate(y, icma, ql.Compounded, FREQ[frequency])
                risk = yield_risk(street_flows(ours, SETTLE), y, frequency)
                compare("Accrued interest", ours.accrued_interest(SETTLE), bond.accruedAmount(), case)
                if day_count == "ACT/ACT-ICMA":
                    compare("Clean price from yield", ours.clean_price(SETTLE, y),
                            bond.cleanPrice(y, icma, ql.Compounded, FREQ[frequency]), case)
                    price = ql.BondPrice(ours.clean_price(SETTLE, y), ql.BondPrice.Clean)
                    compare("Yield from clean price (%)", 100 * ours.yield_from_clean(SETTLE, price.amount()),
                            100 * bond.bondYield(price, icma, ql.Compounded, FREQ[frequency], qd(SETTLE), 1e-12, 500), case)
                    compare("Macaulay duration", risk.macaulay,
                            ql.BondFunctions.duration(bond, rate, ql.Duration.Macaulay), case)
                    compare("Modified duration", risk.duration,
                            ql.BondFunctions.duration(bond, rate, ql.Duration.Modified), case)
                    compare("Convexity", risk.convexity, ql.BondFunctions.convexity(bond, rate), case)

with (DATA / "synthetic_par_curve.csv").open(newline="") as f:
    rows = [(float(r["years"]), float(r["par_yield_decimal"]), int(r["frequency"])) for r in csv.DictReader(f)]
par = [(Bond(100, y, t, m).cashflows(), 100) for t, y, m in rows]
for method in INTERPOLATIONS:
    curve = bootstrap(par, method)
    # Same nodes on QuantLib dates; node times are whole days / 365, so use a day-aligned copy of the curve.
    dates = [qd(SETTLE)] + [qd(SETTLE) + round(t * 365) for t in curve.times]
    times = [(d - dates[0]) / 365 for d in dates[1:]]
    ours_curve = type(curve)(tuple(times), curve.zeros, method)
    if method == "linear-zero":
        theirs = ql.ZeroCurve(dates, [curve.zeros[0], *curve.zeros], ql.Actual365Fixed(), ql.NullCalendar(),
                              ql.Linear(), ql.Continuous)
    else:
        theirs = ql.DiscountCurve(dates, [1.0, *(ours_curve.df(t) for t in times)], ql.Actual365Fixed())
    for day in range(1, 3650, 7):
        compare("Discount factor x 100", 100 * ours_curve.df(day / 365), 100 * theirs.discount(dates[0] + day), f"{method} day {day}")
    handle = ql.YieldTermStructureHandle(theirs)
    with (DATA / "synthetic_portfolio.csv").open(newline="") as f:
        for r in csv.DictReader(f):
            bond = DatedBond(100, float(r["coupon_rate_decimal"]), date.fromisoformat(r["maturity"]), int(r["frequency"]), r["day_count"])
            flows, case = dated_flows(bond, SETTLE), f"{method} {r['bond_id']}"
            dirty = float(r["clean_price_per_100"]) + bond.accrued_interest(SETTLE)
            leg = ql.Leg([ql.SimpleCashFlow(a, qd(d)) for d, a in bond.cashflows(SETTLE)])
            compare("Bond price on curve", ours_curve.present_value(flows), ql.CashFlows.npv(leg, handle, False), case)
            spread = z_spread(flows, ours_curve, dirty)
            theirs_spread = ql.CashFlows.zSpread(leg, dirty, theirs, ql.Actual365Fixed(), ql.Continuous, ql.Annual, False,
                                                 dates[0], dates[0], 1e-13, 1000, 0.0)
            compare("Z-spread (bp)", 1e4 * spread, 1e4 * theirs_spread, case)
            bumped = []
            for bump in (-1e-4, 1e-4):
                quote = ql.QuoteHandle(ql.SimpleQuote(spread + bump))
                shifted = ql.ZeroSpreadedTermStructure(handle, quote, ql.Continuous)
                bumped.append(ql.CashFlows.npv(leg, ql.YieldTermStructureHandle(shifted), False))
            compare("Curve DV01", curve_risk(flows, ours_curve, spread).dv01, (bumped[0] - bumped[1]) / 2, case)

print(f"QuantLib {ql.__version__}; settlement {SETTLE}; prices per 100 face")
print(f"{'Measure':28}{'Largest difference':>20}  Case")
for measure, (diff, case) in worst.items():
    print(f"{measure:28}{diff:20.2e}  {case}")
sys.exit(any(diff > 1e-6 for diff, _ in worst.values()))
