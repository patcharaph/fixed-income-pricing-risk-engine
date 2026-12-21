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

# P04.02 — Settlement Dates, Accrued Interest, Clean and Dirty Price

Code: `src/fixed_income/dated_bond.py`. Demo: `demo_dated.py`.

## Coupon schedule

Coupon dates roll back from maturity in steps of 12/m months. Each date is computed from maturity directly, so a day 30 or 31 is not lost after passing through February. If maturity is a month end, every coupon date is a month end. For settlement date S, the previous coupon date P is the last date on or before S and N is the next one. A coupon paid on S belongs to the seller. There is no business-day adjustment, odd coupon or ex-coupon period.

## Accrued interest

With coupon per period C = F*c/m:

| Convention | Accrued interest |
|---|---|
| ACT/ACT-ICMA | C × days(P, S) / days(P, N) |
| ACT/365F | F × c × days(P, S) / 365 |
| ACT/360 | F × c × days(P, S) / 360 |
| 30/360 | F × c × days30(P, S) / 360 |

days() counts actual days. days30 is the 30/360 bond basis: start day 31 becomes 30; end day 31 becomes 30 only when the start day is 30 or 31.

## Dirty and clean price

w = days(S, N) / days(P, N), always in actual days (street convention).

Dirty = sum(CF_k / (1 + y/m)^(k + w)) for k = 0, ..., n-1 over the n payments after S.

Clean = Dirty − Accrued interest. Markets quote clean prices; the buyer pays dirty.

Implied YTM from a clean price: add accrued interest, then solve Dirty(y) = clean + AI by the same bisection as P04.01.

## Independent checks (in `tests/test_dated_bond.py`)

Bond: 3% semiannual, maturity 15 Mar 2031, face 100, settlement 21 Dec 2026. P = 15 Sep 2026, N = 15 Mar 2027: 97 of 181 days.

1. Accrued interest: ICMA 1.5 × 97/181 = 0.803867; ACT/365F 3 × 97/365; ACT/360 3 × 97/360; 30/360 3 × 96/360 = 0.8.
2. On a coupon date, accrued interest is 0 and the dirty price equals the P04.01 `Bond` price with the same remaining periods.
3. Dirty price at S equals the coupon-date price at P carried forward: P04.01 price × 1.02^(97/181).
4. Across a coupon date the dirty price drops by about one coupon, while the clean price stays almost unchanged.
5. YTM → clean price → YTM round trip for every convention.

## Exercises

1. Move settlement one day at a time towards the next coupon date and watch accrued interest, dirty and clean price.
2. Compare accrued interest under the four conventions for a settlement on the 31st of a month.
3. Price the same bond at a yield equal to its coupon rate between coupon dates. Explain why the clean price is close to, but not exactly, 100 under ACT/ACT-ICMA.

# P04.03 — Zero Curve, Interpolation, Bootstrapping

Code: `src/fixed_income/curve.py`. Demo: `demo_curve.py`. Inputs: `data/synthetic_par_curve.csv`.

## Zero curve

z(t) is the continuously compounded zero rate for time t in years. DF(t) = exp(−z(t) × t).
Forward rate between t1 and t2: f = (z(t2) t2 − z(t1) t1) / (t2 − t1).
Price on the curve = sum(CF × DF(t)). This discounts each payment at its own rate, unlike a single YTM. For a `DatedBond`, t = actual days from settlement / 365 and the result is the dirty price.

## Interpolation

| Method | Linear in t between nodes | Forward rate |
|---|---|---|
| linear-zero | z(t) | Slopes within an interval, jumps at nodes |
| log-linear-df | ln DF(t) | Constant within an interval, jumps at nodes |

Before the first node the zero rate is flat. After the last node the curve raises an error rather than extrapolate.

## Bootstrapping

Sort instruments by final payment. For each one, keep the earlier nodes and solve by bisection the zero rate at its maturity so that its price on the curve equals its given dirty price. A par bond has price 100. Payments falling between nodes use the same interpolation as the finished curve, so every input is repriced even when maturities have gaps (e.g. 3y then 5y). Each instrument needs a distinct final payment date.

## Independent checks (in `tests/test_curve.py`)

1. Annual par yields 2%, 2.5%, 3% for 1–3 years: DF1 = 1/1.02; DF2 = (1 − 0.025 DF1)/1.025; DF3 = (1 − 0.03 (DF1 + DF2))/1.03.
2. 1y and 3y par bonds only, log-linear-df: DF2 = sqrt(DF1 × DF3), so DF3 comes from a quadratic in sqrt(DF3).
3. A flat 3% semiannual par curve gives z = 2 ln(1.015) at every time.
4. Every input bond is repriced under both interpolations, including non-par and dated bonds.

## Exercises

1. Run the demo with both interpolations. Explain why the DFs barely differ, then compare forwards at points inside the 7y–10y interval.
2. Raise only the 5y par yield by 0.10%. Which zero and forward rates change, and why does the 5y–7y forward fall?
3. Explain why the zero curve lies above the par curve at long maturities when the curve slopes upwards.

# P04.04 — Duration, DV01, Convexity, Key Rates, Spread

Code: `src/fixed_income/risk.py`. Demo: `demo_risk.py`. All measures assume fixed cash flows.

## Risk to yield

With PV_k = CF_k / (1 + y/m)^(m t_k) and P = sum(PV_k):

| Measure | Formula |
|---|---|
| Macaulay duration | sum(t × PV) / P |
| Modified duration D | Macaulay / (1 + y/m) = −(dP/dy) / P |
| DV01 | D × P × 0.0001, the fall in price for a 1 bp rise |
| Convexity C | sum(t (t + 1/m) PV) / P / (1 + y/m)^2 = (d²P/dy²) / P |

Estimated price change for a yield shift s: P × (−D s + C s²/2). For a `DatedBond`, P is the dirty price and t counts coupon periods as in P04.02 (`street_flows`).

## Risk to the zero curve and spread

The Z-spread s is the constant, continuously compounded spread for which sum(CF × exp(−(z(t) + s) t)) equals the dirty price; it is solved by bisection. At that spread, effective duration = sum(t × PV) / P and convexity = sum(t² × PV) / P. A parallel curve shift and a spread change enter the price identically, so spread duration and spread DV01 are the same numbers.

Effective duration is larger than modified duration at positive yields because its rate is continuously compounded; there is no division by (1 + y/m).

## Key rate durations

Move one zero-curve node by ±1 bp, keep the other nodes and the Z-spread fixed, and reprice: KRD_i = (P(−1 bp) − P(+1 bp)) / (2 × 0.0001 × P). Payments between nodes respond through the curve's interpolation. The KRDs sum to the effective duration. The bumps are to zero rates, not to the par yields used in bootstrapping, so these are not hedge ratios in par bonds.

## Independent checks (in `tests/test_risk.py`)

1. Zero-coupon 5y at 4% annual: Macaulay 5, modified 5/1.04, convexity 30/1.04².
2. Par bond: modified duration = (1 − (1 + y)^(−n)) / y.
3. Durations and convexities match finite-difference repricing, to yield and to the curve.
4. A dated bond's Macaulay duration is the last-coupon-date value minus the elapsed time (97/181 of a half year).
5. A 6y zero coupon loads 3.0 on each of the 5y and 7y nodes under linear zero rates.
6. KRDs sum to effective duration; price → Z-spread → price round trip.

## Exercises

1. Compare a 5y zero coupon with a 5y 3% bond. Which has the higher duration, and why?
2. Shift yield by ±200 bp. Why is the duration-only estimate too low in both directions?
3. Price an 8y bond. How does its key rate exposure split between the 7y and 10y nodes?

# P04.05 — Portfolio Risk and Scenarios

Code: `src/fixed_income/portfolio.py`. Demo: `demo_portfolio.py`. Inputs: `data/synthetic_portfolio.csv`.

## Valuation

Each bond is quoted at a clean price per 100. Market value V_j = clean price + accrued interest on the settlement date. Each bond's Z-spread is solved so that the zero curve reproduces V_j, which separates curve moves from spread moves.

## Aggregation

Market value and DV01 add up across bonds. Portfolio duration, convexity and key rate durations are averages weighted by market value, so portfolio DV01 = duration × total value × 0.0001. These are durations to the zero curve (continuous rates), not to each bond's own yield.

## Scenarios

A scenario moves zero rates by `short` at the first node (0.5y) and `long` at the last (10y), linearly in time between, and moves every Z-spread by `spread`. Moves are instant. Gain or loss = value at the moved curve and spread − V_j.

The estimate for one bond is V × (−D e + C e²/2), with e = sum(KRD_i × shift_i) / D + spread move. It is a true second-order expansion for parallel moves. For twists the convexity term is an approximation.

"Rates +100 bp" and "Spreads +100 bp" give the same total because cash flows are fixed and every spread moves equally.

## Exercises

1. The steepener barely changes total value. Use the gain or loss by bond to explain why, and say what risk the single DV01 number hides.
2. Which bond has the largest DV01 share, and why is it not the one with the largest market value?
3. Build a scenario on the page that loses more than "Rates and spreads +100 bp". Is it plausible?
