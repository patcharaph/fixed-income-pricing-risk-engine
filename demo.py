from argparse import ArgumentParser
from fixed_income.bond import Bond

parser = ArgumentParser(description="Synthetic fixed-rate bond pricing demo")
parser.add_argument("--face", type=float, default=100_000_000)
parser.add_argument("--coupon", type=float, default=3, help="Annual coupon rate (%)")
parser.add_argument("--years", type=float, default=5)
parser.add_argument("--frequency", type=int, default=1)
parser.add_argument("--yield-pct", type=float, default=4, help="Annual nominal YTM (%)")
parser.add_argument("--market-price", type=float, default=None, help="Optional total currency price for implied YTM")
args = parser.parse_args()
bond = Bond(args.face, args.coupon / 100, args.years, args.frequency)
ytm = args.yield_pct / 100
price = bond.price(ytm)
print("SYNTHETIC BOND — P04.01")
print(f"Face value: {bond.face_value:,.2f} THB; coupon: {args.coupon:.4f}%; YTM: {args.yield_pct:.4f}%")
print(f"{'Time (years)':>12} {'Cash flow (THB)':>20} {'Present value (THB)':>23}")
for k, (years, amount) in enumerate(bond.cashflows(), start=1):
    period_rate = ytm / bond.frequency
    pv = amount / (1 + period_rate) ** k
    print(f"{years:12.4f} {amount:20,.2f} {pv:23,.2f}")
print(f"Total price: {price:,.2f} THB")
print(f"Price per 100: {bond.price_per_100(ytm):.6f}")
market_price = price if args.market_price is None else args.market_price
print(f"YTM implied by market price {market_price:,.2f}: {bond.yield_to_maturity(market_price)*100:.6f}%")
