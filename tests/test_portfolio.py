import unittest
from datetime import date
from math import exp
from pathlib import Path
from tempfile import TemporaryDirectory

from fixed_income.curve import ZeroCurve
from fixed_income.portfolio import (SCENARIOS, Holding, Scenario, holding_risk, portfolio_risk, read_portfolio,
                                    scenario_estimate, scenario_pnl)
from fixed_income.risk import curve_risk, key_rate_durations

CSV = Path(__file__).parents[1] / "data" / "synthetic_portfolio.csv"
SETTLE = date(2026, 12, 21)
CURVE = ZeroCurve((0.5, 1, 2, 3, 5, 7, 10), (0.020, 0.021, 0.023, 0.025, 0.028, 0.030, 0.032))


def risks():
    return [holding_risk(h, CURVE) for h in read_portfolio(CSV, SETTLE)]


class ReadTests(unittest.TestCase):
    def test_market_value_is_clean_plus_accrued(self):
        h = read_portfolio(CSV, SETTLE)[0]
        self.assertEqual(h.name, "SYNTH-GOV-27")
        # 97 days since 15 Sep 2026, ACT/365F.
        self.assertAlmostEqual(h.price, 50e6 * (0.9995 + 0.02 * 97 / 365), places=4)
        self.assertAlmostEqual(h.flows[0][0], 84 / 365, places=14)

    def test_bad_rows(self):
        header, row = CSV.read_text(encoding="utf-8").splitlines()[:2]
        with TemporaryDirectory() as tmp:
            for old, new in (("50000000", "abc"), ("2027-09-15", "2026-01-01"), ("ACT/365F", "ACT/ACT")):
                with self.subTest(new=new), self.assertRaises(ValueError):
                    path = Path(tmp) / "p.csv"
                    path.write_text(f"{header}\n{row.replace(old, new)}\n", encoding="utf-8")
                    read_portfolio(path, SETTLE)


class PortfolioRiskTests(unittest.TestCase):
    def test_holdings_reprice_to_market(self):
        for h in risks():
            with self.subTest(h.holding.name):
                self.assertAlmostEqual(h.risk.price / h.holding.price, 1, places=10)

    def test_value_and_dv01_add_up(self):
        rs = risks()
        total, key_rates = portfolio_risk(rs)
        self.assertAlmostEqual(total.price, sum(h.risk.price for h in rs), places=4)
        self.assertAlmostEqual(total.dv01, sum(h.risk.dv01 for h in rs), places=6)
        self.assertAlmostEqual(sum(d for _, d in key_rates), total.duration, delta=5e-6)

    def test_equals_one_bond_with_all_cash_flows(self):
        # Priced on the curve itself, the portfolio is just its pooled payments.
        flows = [[(1, 5), (4, 105)], [(2, 100)], [(0.5, 3), (8.5, 103)]]
        rs = [holding_risk(Holding(str(i), f, CURVE.present_value(f)), CURVE) for i, f in enumerate(flows)]
        total, key_rates = portfolio_risk(rs)
        pooled = [cf for f in flows for cf in f]
        expected = curve_risk(pooled, CURVE)
        for field in ("price", "macaulay", "duration", "convexity"):
            self.assertAlmostEqual(getattr(total, field), getattr(expected, field), places=7)
        for (_, d), (_, e) in zip(key_rates, key_rate_durations(pooled, CURVE)):
            self.assertAlmostEqual(d, e, places=7)

    def test_empty(self):
        with self.assertRaises(ValueError):
            portfolio_risk([])


class ScenarioTests(unittest.TestCase):
    def zero(self, t, spread=0.01):
        return holding_risk(Holding("zero", [(t, 100)], 100 * exp(-(CURVE.zero(t) + spread) * t)), CURVE)

    def test_shift_shape(self):
        self.assertEqual(Scenario("", 0.01, 0.01).shifts(CURVE.times), [0.01] * 7)
        shifts = Scenario("", -0.005, 0.005).shifts(CURVE.times)
        self.assertAlmostEqual(shifts[0], -0.005)
        self.assertAlmostEqual(shifts[-1], 0.005)
        self.assertAlmostEqual(shifts[4], -0.005 + 0.01 * 4.5 / 9.5)

    def test_zero_coupon_closed_form(self):
        h = self.zero(5)
        twist = -0.005 + 0.01 * 4.5 / 9.5
        for name, scenario, move in (("rates", Scenario("", 0.01, 0.01), 0.01), ("spread", Scenario("", 0, 0, 0.01), 0.01),
                                     ("both", Scenario("", 0.01, 0.01, 0.01), 0.02), ("twist", Scenario("", -0.005, 0.005), twist)):
            with self.subTest(name):
                p = h.holding.price
                self.assertAlmostEqual(scenario_pnl(h, CURVE, scenario), p * (exp(-5 * move) - 1), places=8)
                self.assertAlmostEqual(scenario_estimate(h, scenario), p * (-5 * move + 12.5 * move**2), places=5)

    def test_no_move_no_pnl(self):
        for h in risks():
            self.assertAlmostEqual(scenario_pnl(h, CURVE, Scenario("", 0, 0)) / h.holding.price, 0, places=10)

    def test_estimate_close_to_full_reprice(self):
        rs = risks()
        value = sum(h.holding.price for h in rs)
        for s in SCENARIOS:
            with self.subTest(s.name):
                full = sum(scenario_pnl(h, CURVE, s) for h in rs)
                estimate = sum(scenario_estimate(h, s) for h in rs)
                self.assertLess(abs(full - estimate) / value, 5e-4)

    def test_payment_after_last_node(self):
        with self.assertRaises(ValueError):
            holding_risk(Holding("long", [(11, 100)], 70), CURVE)
