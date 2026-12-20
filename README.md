# Fixed Income Pricing & Risk Engine

Independent project P04 — Applied Financial Engineering & Risk Management

**Status:** P04.01 working starter; the full P04 project is not yet complete.

## Run locally (Python 3.10+)

No third-party libraries are required for this first stage. Open this folder in VS Code, open a terminal, and run:

```powershell
python demo.py
python -m unittest discover -s tests -v
```

For semiannual coupons or to compare price changes:

```powershell
python demo.py --frequency 2
python demo.py --yield-pct 2
python demo.py --yield-pct 3
python demo.py --yield-pct 5
```

Compute implied YTM from a currency price:

```powershell
python demo.py --market-price 95000000
```

Use the debugger (F10) to step through `Bond.cashflows`, `Bond.price` and `Bond.yield_to_maturity`.

## Project structure

- `src/bond.py`: immutable bond inputs, cash flow generator, periodic-YTM price and inverse YTM solver.
- `demo.py`: terminal demo with each cash flow and present value.
- `tests/test_bond.py`: automated regression/validation tests.
- `docs/methodology.md`: financial assumptions, formulas, independent checking.
- `data/synthetic_bond.csv`: illustrative synthetic inputs; the demo uses the same values as defaults.

## Roadmap

- [x] P04.01: regular fixed-rate bond cash flows, pricing and YTM; starter tests
- [ ] P04.02: dates, settlement, accrued interest and clean/dirty prices; day-count conventions
- [ ] P04.03: spot/zero curve, interpolation, bootstrapping
- [ ] P04.04: duration, DV01, convexity, KRD and spread sensitivity
- [ ] P04.05: portfolio risk, scenarios, dashboard and full validation
- [ ] Review, GitHub publication and project-gate acceptance

## Data and limitations

All examples are synthetic and contain no TSFC or other confidential data. No live market data is used.
This stage prices regular non-callable bonds on a coupon date immediately after coupon payment; there is no accrued interest at that point.
Yield is annual nominal, compounded at coupon frequency. No calendar, irregular coupon, day-count, default, optionality, transaction costs or term-structure discounting yet. The YTM solver is numerical and intended for ordinary bond inputs. Not a production valuation or risk system.
