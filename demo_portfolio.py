import csv
from argparse import ArgumentParser
from datetime import date
from pathlib import Path

from fixed_income.bond import Bond
from fixed_income.curve import INTERPOLATIONS, bootstrap
from fixed_income.portfolio import SCENARIOS, holding_risk, portfolio_risk, read_portfolio, scenario_estimate, scenario_pnl

DATA = Path(__file__).parent / "data"
parser = ArgumentParser(description="Synthetic portfolio: market value, risk and scenarios")
parser.add_argument("--portfolio", type=Path, default=DATA / "synthetic_portfolio.csv")
parser.add_argument("--curve", type=Path, default=DATA / "synthetic_par_curve.csv")
parser.add_argument("--interpolation", choices=INTERPOLATIONS, default="linear-zero")
parser.add_argument("--settlement", type=date.fromisoformat, default=date(2026, 12, 21), help="YYYY-MM-DD")
args = parser.parse_args()

with args.curve.open(newline="") as f:
    par_bonds = [Bond(100, float(r["par_yield_decimal"]), float(r["years"]), int(r["frequency"])) for r in csv.DictReader(f)]
curve = bootstrap([(b.cashflows(), 100) for b in par_bonds], args.interpolation)
risks = [holding_risk(h, curve) for h in read_portfolio(args.portfolio, args.settlement)]
total, key_rates = portfolio_risk(risks)

print("SYNTHETIC PORTFOLIO — P04.05")
print(f"Settlement {args.settlement}; {len(risks)} bonds; amounts in THB")
print(f"\n{'Bond':16}{'Market value':>16}{'Weight':>9}{'Z-spread bp':>13}{'Duration':>10}{'Convexity':>11}{'DV01':>12}{'DV01 share':>12}")
for h in risks:
    r = h.risk
    print(f"{h.holding.name:16}{r.price:16,.0f}{r.price / total.price:9.1%}{h.spread * 1e4:13.1f}{r.duration:10.4f}{r.convexity:11.4f}{r.dv01:12,.0f}{r.dv01 / total.dv01:12.1%}")
print(f"{'Total':16}{total.price:16,.0f}{1:9.1%}{'':13}{total.duration:10.4f}{total.convexity:11.4f}{total.dv01:12,.0f}{1:12.1%}")

print(f"\n{'Key rate':>9}{'KRD':>10}{'KR DV01':>12}")
for t, d in key_rates:
    print(f"{t:8g}y{d:10.4f}{d * total.price * 1e-4:12,.0f}")

print(f"\n{'Scenario':28}{'Full reprice':>14}{'% of value':>12}{'Estimate':>14}{'Difference':>12}")
for s in SCENARIOS:
    full, est = sum(scenario_pnl(h, curve, s) for h in risks), sum(scenario_estimate(h, s) for h in risks)
    print(f"{s.name:28}{full:14,.0f}{full / total.price:12.2%}{est:14,.0f}{full - est:12,.0f}")
