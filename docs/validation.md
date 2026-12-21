# Validation Summary — P04.01 to P04.05

Settlement date for all figures: 21 December 2026. All data are synthetic. This is the developer's own testing, not an independent model review.

## Evidence

| Area | Checked against |
|---|---|
| Price, YTM (P04.01) | Closed-form annuity, par/zero-coupon cases, round trips, QuantLib |
| Schedule, accrued interest, clean/dirty (P04.02) | Hand-counted days, month-end and leap-year cases, consistency with P04.01, QuantLib |
| Zero curve, bootstrap (P04.03) | Hand-derived discount factors, closed form for a maturity gap, repricing of every input; interpolation and discounting against QuantLib |
| Duration, DV01, convexity, KRD, Z-spread (P04.04) | Closed forms, finite differences, KRDs summing to duration; all except KRD against QuantLib |
| Portfolio, scenarios (P04.05) | Pooled cash flows treated as one bond, zero-coupon closed forms, estimate against full repricing |
| Web page | Every calculation area compared with Python in `tests/test_web_parity.py` |

Unit tests: `uv run pytest -v`; latest output in `docs/test-results.txt`. The web comparison needs Node.js and is skipped without it.

## QuantLib benchmark

Run `uv run --with QuantLib python validation/quantlib_check.py`. It covers 4 maturities, 4 frequencies, 4 day counts and 4 yields, plus the synthetic curve and portfolio under both interpolations, and fails if any difference exceeds 1e-6.

```text
QuantLib 1.44.1; settlement 2026-12-21; prices per 100 face
Measure                       Largest difference  Case
Accrued interest                        1.09e-14  2035-05-25 freq 1 30/360 yield 9.0%
Clean price from yield                  7.53e-13  2035-05-25 freq 12 ACT/ACT-ICMA yield 9.0%
Yield from clean price (%)              4.66e-10  2029-02-28 freq 2 ACT/ACT-ICMA yield -0.5%
Macaulay duration                       1.78e-14  2035-05-25 freq 12 ACT/ACT-ICMA yield 4.0%
Modified duration                       1.78e-14  2035-05-25 freq 12 ACT/ACT-ICMA yield 4.0%
Convexity                               2.13e-13  2035-05-25 freq 12 ACT/ACT-ICMA yield 4.0%
Discount factor x 100                   1.42e-14  log-linear-df day 3613
Bond price on curve                     0.00e+00  log-linear-df SYNTH-CORP-35
Z-spread (bp)                           1.08e-07  linear-zero SYNTH-GOV-27
Curve DV01                              8.13e-09  log-linear-df SYNTH-CORP-35
```

Not covered by QuantLib: the bootstrap solver itself, key rate durations and portfolio scenarios. These rest on the unit tests above. The curve comparison uses node times rounded to whole days.

## Excel check

`validation/bond_check.xlsx` recalculates price, YTM, accrued interest, clean/dirty price, duration, DV01, convexity, portfolio value and scenarios with live formulas. On the sample inputs all 30 checks match: 22 against Python and 8 against Excel's own functions (`PV`, `PRICE`, `YIELD`, `DURATION`, `MDURATION`) or a repricing test.

The zero rates and Z-spreads are pasted from Python, because Excel has no function that solves them. The workbook proves them by repricing every par bond to 100 and every holding to its market value. It uses linear zero rates only and does not cover key rate durations. The Python column stays at the sample values, so it shows "Differs" after an input changes.

Rebuild after a change to the package or sample data: `uv run --with openpyxl python validation/build_bond_check.py`, then open and save the file in Excel.

## Known limitations

- No holiday calendar, business-day adjustment, T+n settlement, odd coupons or ex-coupon period.
- Fixed, non-callable cash flows and long positions only. No default, liquidity or trading cost.
- One zero curve, ending at 10 years, with no extrapolation. Forward rates jump at nodes under both interpolations.
- Key rate durations bump zero rates, so they are not hedge ratios in par bonds.
- Scenarios are instant and hypothetical, with no probability attached. They are not VaR, and they ignore carry and roll-down. All Z-spreads move by the same amount.
- Prices, curve and holdings are synthetic. Nothing has been checked against market data.
