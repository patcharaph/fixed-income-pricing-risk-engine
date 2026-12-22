# Fixed Income Pricing & Risk Engine

Independent project P04 — Applied Financial Engineering & Risk Management

**Status:** P04.01–P04.05 working and tested; final review and project-gate acceptance are still open.

## Run locally (Python 3.10+)

No third-party runtime libraries are required. The code is the `fixed_income` package (src layout), run through [uv](https://docs.astral.sh/uv/). Open this folder in VS Code, open a terminal, and run:

```powershell
uv run python demo.py
uv run pytest -v
```

For semiannual coupons or to compare price changes:

```powershell
uv run python demo.py --frequency 2
uv run python demo.py --yield-pct 2
uv run python demo.py --yield-pct 3
uv run python demo.py --yield-pct 5
```

Compute implied YTM from a currency price:

```powershell
uv run python demo.py --market-price 95000000
```

Use the debugger (F10) to step through `Bond.cashflows`, `Bond.price` and `Bond.yield_to_maturity`.

Price between coupon dates (P04.02): accrued interest, dirty and clean price on a settlement date:

```powershell
uv run python demo_dated.py
uv run python demo_dated.py --settlement 2027-01-31 --day-count ACT/365F
uv run python demo_dated.py --clean-price 95000000
```

Day counts: `ACT/ACT-ICMA` (default), `ACT/365F`, `ACT/360`, `30/360`.

Bootstrap a zero curve from synthetic par yields and price a bond on it (P04.03):

```powershell
uv run python demo_curve.py
uv run python demo_curve.py --interpolation log-linear-df
uv run python demo_curve.py --coupon 5 --years 8
```

Duration, DV01, convexity, key rate durations and Z-spread (P04.04):

```powershell
uv run python demo_risk.py
uv run python demo_risk.py --years 8 --yield-pct 3.5
```

Portfolio market value, risk and scenarios (P04.05):

```powershell
uv run python demo_portfolio.py
uv run python demo_portfolio.py --settlement 2027-01-29 --interpolation log-linear-df
```

Or use the browser page, with charts (no server or install needed). It opens on **Bond calculation**: pick a bond, type a yield or a price, and get the settlement amount:

```powershell
start web\bond-calculator.html
```

## Project structure

- `src/fixed_income/bond.py`: immutable bond inputs, cash flow generator, periodic-YTM price and inverse YTM solver (`solve_yield`).
- `src/fixed_income/dated_bond.py`: dated coupon schedule, day counts, accrued interest, dirty/clean price and YTM from clean price.
- `src/fixed_income/curve.py`: zero curve, interpolation, forward rates, curve pricing and bootstrapping.
- `src/fixed_income/risk.py`: yield and curve/spread risk, key rate durations and Z-spread.
- `src/fixed_income/portfolio.py`: holdings from CSV, aggregated risk, curve and spread scenarios.
- `demo.py`: terminal demo with each cash flow and present value.
- `demo_dated.py`: terminal demo of accrued interest and clean/dirty price on a settlement date.
- `demo_curve.py`: terminal demo of the bootstrapped curve and a bond priced on it.
- `demo_risk.py`: terminal demo of risk measures, yield shifts and key rates.
- `demo_portfolio.py`: terminal demo of portfolio risk and scenarios.
- `validation/quantlib_check.py`: optional benchmark against QuantLib (not a project dependency).
- `validation/bond_check.xlsx`: Excel recalculation with live formulas, compared with Python; built by `validation/build_bond_check.py`.
- `tests/`: automated regression/validation tests.
- `web/bond-calculator.html`: interactive single-page calculator with a Bond calculation tab and tabs for P04.01–P04.05. Yield to call/put and the T+2 weekday default exist only on this page. Its `model` script is a hand-written port of the Python package; change both together. `tests/test_web_parity.py` compares them (needs Node.js, skipped without it).
- `docs/methodology.md`: financial assumptions, formulas, independent checking.
- `docs/validation.md`: what was checked, against what, and known limitations.
- `data/synthetic_bond.csv`: illustrative synthetic inputs; the demo uses the same values as defaults.
- `data/synthetic_par_curve.csv`: illustrative synthetic par yields read by `demo_curve.py`, `demo_risk.py` and `demo_portfolio.py`.
- `data/synthetic_portfolio.csv`: illustrative synthetic holdings with clean prices.

## Roadmap

- [x] P04.01: regular fixed-rate bond cash flows, pricing and YTM; starter tests
- [x] P04.02: dates, settlement, accrued interest and clean/dirty prices; day-count conventions
- [x] P04.03: spot/zero curve, interpolation, bootstrapping
- [x] P04.04: duration, DV01, convexity, KRD and spread sensitivity
- [x] P04.05: portfolio risk, scenarios, dashboard and full validation
- [ ] Review, GitHub publication and project-gate acceptance

## Data and limitations

All examples are synthetic and contain no TSFC or other confidential data. No live market data is used.
Bonds are regular and non-callable. Coupon dates roll back from maturity with no business-day adjustment, holiday calendar, odd first/last coupon or ex-coupon period. Settlement is given as a date; the package has no T+n rule.
Yield is annual nominal, compounded at coupon frequency; fractional periods use actual days (street convention). No default, optionality, or transaction costs yet. The zero curve is a single curve with no extrapolation beyond its last node, smoothing or a credit model; the Z-spread is one constant that absorbs credit, liquidity and any other price difference. The YTM solver is numerical and intended for ordinary bond inputs. Not a production valuation or risk system.
