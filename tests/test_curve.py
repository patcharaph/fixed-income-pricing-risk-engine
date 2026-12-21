import unittest
from datetime import date
from math import exp, log, sqrt

from fixed_income.bond import Bond
from fixed_income.curve import INTERPOLATIONS, ZeroCurve, bootstrap, dated_flows
from fixed_income.dated_bond import DatedBond


def par(rate, years, frequency=1):
    return Bond(100, rate, years, frequency).cashflows(), 100


class ZeroCurveTests(unittest.TestCase):
    def test_nodes_and_flat_start(self):
        for method in INTERPOLATIONS:
            with self.subTest(method=method):
                c = ZeroCurve((1, 3), (0.02, 0.04), method)
                self.assertEqual(c.df(0), 1)
                self.assertAlmostEqual(c.zero(0.5), 0.02, places=14)
                self.assertAlmostEqual(c.zero(1), 0.02, places=14)
                self.assertAlmostEqual(c.zero(3), 0.04, places=14)
                self.assertAlmostEqual(c.df(3), exp(-0.12), places=14)

    def test_linear_zero_midpoint(self):
        self.assertAlmostEqual(ZeroCurve((1, 3), (0.02, 0.04)).zero(2), 0.03, places=14)

    def test_log_linear_df_midpoint_is_geometric_mean(self):
        c = ZeroCurve((1, 3), (0.02, 0.04), "log-linear-df")
        self.assertAlmostEqual(c.df(2), sqrt(c.df(1) * c.df(3)), places=14)

    def test_forward_links_discount_factors(self):
        c = ZeroCurve((1, 3), (0.02, 0.04))
        self.assertAlmostEqual(c.df(1) * exp(-c.forward(1, 3) * 2), c.df(3), places=14)

    def test_log_linear_df_forward_is_constant_between_nodes(self):
        c = ZeroCurve((1, 3), (0.02, 0.04), "log-linear-df")
        # (0.04 * 3 - 0.02 * 1) / 2 = 5%
        for start, end in ((1, 1.5), (1.5, 2.2), (2.2, 3)):
            self.assertAlmostEqual(c.forward(start, end), 0.05, places=12)

    def test_invalid(self):
        for times, zeros, method in (
            ((), (), "linear-zero"),
            ((1, 2), (0.02,), "linear-zero"),
            ((2, 1), (0.02, 0.02), "linear-zero"),
            ((1, 1), (0.02, 0.02), "linear-zero"),
            ((0, 1), (0.02, 0.02), "linear-zero"),
            ((1,), (float("nan"),), "linear-zero"),
            ((1,), (0.02,), "cubic"),
        ):
            with self.subTest(times=times, method=method), self.assertRaises(ValueError):
                ZeroCurve(times, zeros, method)

    def test_no_extrapolation(self):
        c = ZeroCurve((1, 3), (0.02, 0.04))
        for t in (-0.1, 3.01, float("nan")):
            with self.subTest(t=t), self.assertRaises(ValueError):
                c.df(t)
        with self.assertRaises(ValueError):
            c.forward(2, 2)


class BootstrapTests(unittest.TestCase):
    def test_hand_values_annual_par(self):
        d1 = 1 / 1.02
        d2 = (1 - 0.025 * d1) / 1.025
        d3 = (1 - 0.03 * (d1 + d2)) / 1.03
        for method in INTERPOLATIONS:
            with self.subTest(method=method):
                c = bootstrap([par(0.02, 1), par(0.025, 2), par(0.03, 3)], method)
                for t, d in ((1, d1), (2, d2), (3, d3)):
                    self.assertAlmostEqual(c.df(t), d, places=10)

    def test_gap_matches_closed_form(self):
        # No 2y bond: log-linear gives d2 = sqrt(d1 d3), so x = sqrt(d3) solves
        # 1.03 x^2 + 0.03 sqrt(d1) x + 0.03 d1 - 1 = 0.
        d1 = 1 / 1.02
        b = 0.03 * sqrt(d1)
        x = (-b + sqrt(b * b - 4 * 1.03 * (0.03 * d1 - 1))) / (2 * 1.03)
        c = bootstrap([par(0.02, 1), par(0.03, 3)], "log-linear-df")
        self.assertAlmostEqual(c.df(3), x * x, places=10)

    def test_flat_par_curve_gives_flat_zero(self):
        for method in INTERPOLATIONS:
            c = bootstrap([par(0.03, y, 2) for y in (0.5, 1, 2, 5, 10)], method)
            for t in (0.25, 1, 3.7, 10):
                with self.subTest(method=method, t=t):
                    self.assertAlmostEqual(c.zero(t), 2 * log(1.015), places=10)

    def test_reprices_inputs_in_any_order(self):
        inputs = [par(0.032, 10, 2), par(0.02, 0.5, 2), par(0.028, 5, 2),
                  (Bond(100, 0.05, 7, 2).cashflows(), 112.5), (Bond(100, 0, 1).cashflows(), 97.9)]
        for method in INTERPOLATIONS:
            c = bootstrap(inputs, method)
            for flows, price in inputs:
                with self.subTest(method=method, maturity=flows[-1][0]):
                    self.assertAlmostEqual(c.present_value(flows), price, places=8)

    def test_negative_rate(self):
        c = bootstrap([(Bond(100, 0, 1).cashflows(), 100.5)])
        self.assertAlmostEqual(c.zero(1), -log(1.005), places=10)

    def test_dated_bonds(self):
        settle = date(2026, 12, 21)
        bonds = [DatedBond(100, 0.02, date(2027, 9, 15)), DatedBond(100, 0.03, date(2031, 3, 15))]
        self.assertAlmostEqual(dated_flows(bonds[0], settle)[0][0], 84 / 365, places=14)
        inputs = [(dated_flows(b, settle), b.dirty_price(settle, y)) for b, y in zip(bonds, (0.02, 0.028))]
        c = bootstrap(inputs)
        for flows, price in inputs:
            self.assertAlmostEqual(c.present_value(flows), price, places=8)

    def test_invalid(self):
        for name, inputs in (
            ("empty", []),
            ("same maturity twice", [par(0.02, 1), par(0.021, 1)]),
            ("nonpositive price", [(Bond(100, 0.02, 1).cashflows(), 0)]),
            # Coupons at 1y alone are worth more than the 2y price.
            ("price below known coupons", [par(0.02, 1), (Bond(100, 0.5, 2).cashflows(), 40)]),
        ):
            with self.subTest(name), self.assertRaises(ValueError):
                bootstrap(inputs)
