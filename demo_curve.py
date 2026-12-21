import csv
from argparse import ArgumentParser
from math import expm1
from pathlib import Path

from fixed_income.bond import Bond
from fixed_income.curve import INTERPOLATIONS, bootstrap

parser = ArgumentParser(description="Bootstrap a zero curve from synthetic par yields and price a bond on it")
parser.add_argument("--curve", type=Path, default=Path(__file__).parent / "data" / "synthetic_par_curve.csv")
parser.add_argument("--interpolation", choices=INTERPOLATIONS, default="linear-zero")
parser.add_argument("--face", type=float, default=100_000_000)
parser.add_argument("--coupon", type=float, default=3, help="Annual coupon rate (%%)")
parser.add_argument("--years", type=float, default=5)
parser.add_argument("--frequency", type=int, default=2)
args = parser.parse_args()

with args.curve.open(newline="") as f:
    par_bonds = [Bond(100, float(r["par_yield_decimal"]), float(r["years"]), int(r["frequency"])) for r in csv.DictReader(f)]
curve = bootstrap([(b.cashflows(), 100) for b in par_bonds], args.interpolation)

print("SYNTHETIC ZERO CURVE — P04.03")
print(f"Interpolation: {args.interpolation}; forward = continuous rate from the previous node")
print(f"{'Years':>6} {'Par %':>9} {'Zero cont. %':>13} {'Zero annual %':>14} {'Forward %':>10} {'DF':>10} {'Reprice':>11}")
prev = 0.0
for b, t, z in zip(sorted(par_bonds, key=lambda b: b.years), curve.times, curve.zeros):
    print(f"{t:6.2f} {b.coupon_rate * 100:9.4f} {z * 100:13.4f} {expm1(z) * 100:14.4f} "
          f"{curve.forward(prev, t) * 100:10.4f} {curve.df(t):10.6f} {curve.present_value(b.cashflows()):11.6f}")
    prev = t

bond = Bond(args.face, args.coupon / 100, args.years, args.frequency)
price = curve.present_value(bond.cashflows())
print(f"\nBond: face {bond.face_value:,.2f} THB; coupon {args.coupon:.4f}%; {bond.years:g} years; frequency {bond.frequency}")
print(f"Price on curve: {price:,.2f} THB ({100 * price / bond.face_value:.6f} per 100)")
print(f"Equivalent YTM: {bond.yield_to_maturity(price) * 100:.6f}%")
