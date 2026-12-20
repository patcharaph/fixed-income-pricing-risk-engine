from argparse import ArgumentParser
from datetime import date

from fixed_income.dated_bond import DAY_COUNTS, DatedBond

parser = ArgumentParser(description="Synthetic bond: accrued interest and clean/dirty price on a settlement date")
parser.add_argument("--face", type=float, default=100_000_000)
parser.add_argument("--coupon", type=float, default=3, help="Annual coupon rate (%%)")
parser.add_argument("--maturity", type=date.fromisoformat, default=date(2031, 3, 15), help="YYYY-MM-DD")
parser.add_argument("--settlement", type=date.fromisoformat, default=date(2026, 12, 21), help="YYYY-MM-DD")
parser.add_argument("--frequency", type=int, default=2)
parser.add_argument("--day-count", choices=DAY_COUNTS, default="ACT/ACT-ICMA")
parser.add_argument("--yield-pct", type=float, default=4, help="Annual nominal YTM (%%)")
parser.add_argument("--clean-price", type=float, default=None, help="Optional currency clean price for implied YTM")
args = parser.parse_args()

bond = DatedBond(args.face, args.coupon / 100, args.maturity, args.frequency, args.day_count)
ytm = args.yield_pct / 100
prev, upcoming = bond.coupon_dates(args.settlement)
ai, dirty, clean = bond.accrued_interest(args.settlement), bond.dirty_price(args.settlement, ytm), bond.clean_price(args.settlement, ytm)
per100 = lambda x: 100 * x / bond.face_value

print("SYNTHETIC BOND — P04.02")
print(f"Face {bond.face_value:,.2f} THB; coupon {args.coupon:.4f}%; maturity {bond.maturity}; frequency {bond.frequency}; {bond.day_count}")
print(f"Settlement {args.settlement}; last coupon {prev}; next coupon {upcoming[0]}; "
      f"{(args.settlement - prev).days} of {(upcoming[0] - prev).days} days accrued")
print(f"{'Pay date':>12} {'Cash flow (THB)':>20}")
for d, amount in bond.cashflows(args.settlement):
    print(f"{d!s:>12} {amount:20,.2f}")
print(f"YTM {args.yield_pct:.4f}%")
print(f"{'':16}{'THB':>20} {'Per 100':>12}")
for name, value in (("Dirty price", dirty), ("Accrued interest", ai), ("Clean price", clean)):
    print(f"{name:16}{value:20,.2f} {per100(value):12.6f}")
quoted = clean if args.clean_price is None else args.clean_price
print(f"YTM implied by clean price {quoted:,.2f}: {bond.yield_from_clean(args.settlement, quoted) * 100:.6f}%")
