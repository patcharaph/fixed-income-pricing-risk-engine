# P04.01 — Bond Pricing Methodology

## Cash flow convention

For face amount F, annual coupon c, maturity T years and payment frequency m,
N = T*m must be a positive integer. Coupon per period C = F*c/m.
Each regular payment is C; the last payment is C + F.

## Price and yield

P = sum(CF_k / (1 + y/m)^k) for k = 1,...,N.
y is annual nominal YTM entered as a decimal (4% = 0.04).
Price per 100 = P/F*100. At the assumed settlement on a coupon date after payment, accrued interest is zero, so clean price and dirty price coincide.

For nonnegative cash flows and positive redemption, PV is strictly decreasing in y for y > -m. Bisection finds the yield for which PV matches a given total currency price.

## Independent sample calculation

Face: THB 100,000,000. Coupon: 3% annual. Maturity: 5 years. YTM: 4% annual.

Coupon = 3,000,000.
An independent closed-form annuity check is:

P = 3,000,000 * (1 - 1.04^(-5))/0.04 + 100,000,000 / 1.04^5.

Run the demo and compare the result to this calculation. The automated tests check analytic benchmark, cash flows, par/discount/premium, zero-coupon, zero and negative yield, semiannual and YTM round-trip, and invalid inputs.

## Three exercises

1. Price at yield 3%, explain why it is at par.
2. Price at yield 5%, compare with price at 4%.
3. Set frequency to 2, keep annual coupon rate 3%, explain per-period coupon, yield and number of periods.
