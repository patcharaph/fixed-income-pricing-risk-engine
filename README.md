# Fixed Income Pricing & Risk Engine

Independent project P04 — Applied Financial Engineering & Risk Management

**Status:** P04.01–P04.02 working; the full P04 project is not yet complete.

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

## Project structure

- `src/fixed_income/bond.py`: immutable bond inputs, cash flow generator, periodic-YTM price and inverse YTM solver (`solve_yield`).
- `src/fixed_income/dated_bond.py`: dated coupon schedule, day counts, accrued interest, dirty/clean price and YTM from clean price.
- `demo.py`: terminal demo with each cash flow and present value.
- `demo_dated.py`: terminal demo of accrued interest and clean/dirty price on a settlement date.
- `tests/`: automated regression/validation tests.
- `web/bond-calculator.html`: interactive single-page price/yield calculator (P04.01 model).
- `docs/methodology.md`: financial assumptions, formulas, independent checking.
- `data/synthetic_bond.csv`: illustrative synthetic inputs; the demo uses the same values as defaults.

## Roadmap

- [x] P04.01: regular fixed-rate bond cash flows, pricing and YTM; starter tests
- [x] P04.02: dates, settlement, accrued interest and clean/dirty prices; day-count conventions
- [ ] P04.03: spot/zero curve, interpolation, bootstrapping
- [ ] P04.04: duration, DV01, convexity, KRD and spread sensitivity
- [ ] P04.05: portfolio risk, scenarios, dashboard and full validation
- [ ] Review, GitHub publication and project-gate acceptance

## Data and limitations

All examples are synthetic and contain no TSFC or other confidential data. No live market data is used.
Bonds are regular and non-callable. Coupon dates roll back from maturity with no business-day adjustment, holiday calendar, odd first/last coupon or ex-coupon period. Settlement is given as a date; there is no T+n rule.
Yield is annual nominal, compounded at coupon frequency; fractional periods use actual days (street convention). No default, optionality, transaction costs or term-structure discounting yet. The YTM solver is numerical and intended for ordinary bond inputs. Not a production valuation or risk system.
