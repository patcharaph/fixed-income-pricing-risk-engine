import csv
from argparse import ArgumentParser
from pathlib import Path

from fixed_income.bond import Bond
from fixed_income.curve import INTERPOLATIONS, bootstrap
from fixed_income.risk import curve_risk, key_rate_durations, yield_risk, z_spread

parser = ArgumentParser(description="Synthetic bond: duration, DV01, convexity, key rates and Z-spread")
parser.add_argument("--curve", type=Path, default=Path(__file__).parent / "data" / "synthetic_par_curve.csv")
parser.add_argument("--interpolation", choices=INTERPOLATIONS, default="linear-zero")
parser.add_argument("--face", type=float, default=100_000_000)
parser.add_argument("--coupon", type=float, default=3, help="Annual coupon rate (%%)")
parser.add_argument("--years", type=float, default=5)
parser.add_argument("--frequency", type=int, default=2)
parser.add_argument("--yield-pct", type=float, default=4, help="Annual nominal YTM (%%) that sets the bond price")
args = parser.parse_args()

with args.curve.open(newline="") as f:
    par_bonds = [Bond(100, float(r["par_yield_decimal"]), float(r["years"]), int(r["frequency"])) for r in csv.DictReader(f)]
curve = bootstrap([(b.cashflows(), 100) for b in par_bonds], args.interpolation)

bond = Bond(args.face, args.coupon / 100, args.years, args.frequency)
flows, ytm = bond.cashflows(), args.yield_pct / 100
y_risk = yield_risk(flows, ytm, bond.frequency)
spread = z_spread(flows, curve, y_risk.price)
c_risk = curve_risk(flows, curve, spread)

print("SYNTHETIC BOND RISK — P04.04")
print(f"Face {bond.face_value:,.2f} THB; coupon {args.coupon:.4f}%; {bond.years:g} years; frequency {bond.frequency}; YTM {args.yield_pct:.4f}%")
print(f"Price {y_risk.price:,.2f} THB; Z-spread over curve {spread * 1e4:.4f} bp")
print(f"\n{'':22}{'To YTM':>16} {'To curve/spread':>16}")
print(f"{'Macaulay duration':22}{y_risk.macaulay:16.6f} {c_risk.macaulay:16.6f}")
print(f"{'Modified/eff. duration':22}{y_risk.duration:16.6f} {c_risk.duration:16.6f}")
print(f"{'DV01 (THB)':22}{y_risk.dv01:16,.2f} {c_risk.dv01:16,.2f}")
print(f"{'Convexity':22}{y_risk.convexity:16.6f} {c_risk.convexity:16.6f}")

print(f"\n{'Yield shift':>12} {'Full reprice':>16} {'Duration only':>16} {'With convexity':>16}")
for bp in (-200, -100, -50, 50, 100, 200):
    s = bp / 1e4
    print(f"{bp:+9d} bp {bond.price(ytm + s) - y_risk.price:16,.0f} {-y_risk.duration * y_risk.price * s:16,.0f} {y_risk.price_change(s):16,.0f}")

print(f"\n{'Key rate':>9} {'KRD':>10} {'KR DV01 (THB)':>16}")
krds = key_rate_durations(flows, curve, spread)
for t, d in krds:
    print(f"{t:8g}y {d:10.6f} {d * c_risk.price * 1e-4:16,.2f}")
total = sum(d for _, d in krds)
print(f"{'Total':>9} {total:10.6f} {total * c_risk.price * 1e-4:16,.2f}")
