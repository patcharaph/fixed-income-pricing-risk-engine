import unittest
from datetime import date

from fixed_income.bond import Bond
from fixed_income.curve import INTERPOLATIONS, ZeroCurve, bootstrap, dated_flows
from fixed_income.dated_bond import DatedBond
from fixed_income.risk import curve_risk, key_rate_durations, shift_curve, street_flows, yield_risk, z_spread

BOND = Bond(100, 0.03, 5, 2)
FLOWS = BOND.cashflows()


def curve(method="linear-zero"):
    return ZeroCurve((0.5, 1, 2, 3, 5, 7, 10), (0.020, 0.021, 0.023, 0.025, 0.028, 0.030, 0.032), method)


class YieldRiskTests(unittest.TestCase):
    def test_zero_coupon_closed_form(self):
        r = yield_risk(Bond(100, 0, 5).cashflows(), 0.04, 1)
        self.assertAlmostEqual(r.macaulay, 5, places=12)
        self.assertAlmostEqual(r.duration, 5 / 1.04, places=12)
        self.assertAlmostEqual(r.convexity, 5 * 6 / 1.04**2, places=12)
        self.assertAlmostEqual(r.dv01, 100 / 1.04**5 * 5 / 1.04 / 10000, places=12)

    def test_par_bond_closed_form(self):
        # Modified duration of a par bond = (1 - (1 + y)^-n) / y.
        r = yield_risk(Bond(100, 0.04, 5).cashflows(), 0.04, 1)
        self.assertAlmostEqual(r.duration, (1 - 1.04**-5) / 0.04, places=12)

    def test_matches_finite_differences(self):
        h = 1e-4
        up, mid, down = (BOND.price(0.04 + s) for s in (h, 0, -h))
        r = yield_risk(FLOWS, 0.04, 2)
        self.assertAlmostEqual(r.price, mid, places=10)
        self.assertAlmostEqual(r.duration, (down - up) / (2 * h * mid), places=6)
        self.assertAlmostEqual(r.convexity, (up + down - 2 * mid) / (h * h * mid), places=4)

    def test_convexity_improves_estimate(self):
        r = yield_risk(FLOWS, 0.04, 2)
        for shift in (-0.02, 0.02):
            with self.subTest(shift=shift):
                actual = BOND.price(0.04 + shift) - r.price
                duration_only = -r.duration * r.price * shift
                self.assertGreater(actual, duration_only)
                self.assertLess(abs(actual - r.price_change(shift)), abs(actual - duration_only) / 10)

    def test_dated_bond(self):
        bond, settle = DatedBond(100, 0.03, date(2031, 3, 15)), date(2026, 12, 21)
        r = yield_risk(street_flows(bond, settle), 0.04, 2)
        self.assertAlmostEqual(r.price, bond.dirty_price(settle, 0.04), places=10)
        # Same payments seen 97/181 of a half-year period after the last coupon date.
        at_coupon = yield_risk(Bond(100, 0.03, 4.5, 2).cashflows(), 0.04, 2)
        self.assertAlmostEqual(r.macaulay, at_coupon.macaulay - 97 / 181 / 2, places=12)

    def test_invalid_yield(self):
        for y in (-2, float("nan")):
            with self.subTest(y=y), self.assertRaises(ValueError):
                yield_risk(FLOWS, y, 2)


class CurveRiskTests(unittest.TestCase):
    def test_matches_parallel_reprice(self):
        h = 1e-4
        for method in INTERPOLATIONS:
            with self.subTest(method=method):
                c = curve(method)
                up, mid, down = (shift_curve(c, s).present_value(FLOWS) for s in (h, 0, -h))
                r = curve_risk(FLOWS, c)
                self.assertAlmostEqual(r.price, mid, places=10)
                self.assertAlmostEqual(r.duration, (down - up) / (2 * h * mid), places=6)
                self.assertAlmostEqual(r.convexity, (up + down - 2 * mid) / (h * h * mid), places=4)

    def test_key_rates_sum_to_duration(self):
        for method in INTERPOLATIONS:
            for years in (0.5, 5, 8.5, 10):
                with self.subTest(method=method, years=years):
                    flows = Bond(100, 0.03, years, 2).cashflows()
                    krd = key_rate_durations(flows, curve(method), 0.01)
                    # A 1 bp central difference is off by about h^2 T^3 / 6, i.e. 2e-6 at 10 years.
                    self.assertAlmostEqual(sum(d for _, d in krd), curve_risk(flows, curve(method), 0.01).duration, delta=5e-6)

    def test_zero_coupon_loads_on_neighbouring_nodes(self):
        # 6y sits midway between 5y and 7y: linear zero rates split its 6y duration equally.
        krd = dict(key_rate_durations([(6, 100)], curve()))
        self.assertAlmostEqual(krd[5], 3, places=6)
        self.assertAlmostEqual(krd[7], 3, places=6)
        self.assertEqual([krd[t] for t in (0.5, 1, 2, 3, 10)], [0] * 5)

    def test_payment_after_last_node(self):
        with self.assertRaises(ValueError):
            curve_risk([(11, 100)], curve())


class SpreadTests(unittest.TestCase):
    def test_zero_spread_on_curve_price(self):
        self.assertAlmostEqual(z_spread(FLOWS, curve(), curve().present_value(FLOWS)), 0, places=10)

    def test_roundtrip(self):
        for spread in (-0.005, 0.0125, 0.08):
            with self.subTest(spread=spread):
                price = curve_risk(FLOWS, curve(), spread).price
                self.assertAlmostEqual(z_spread(FLOWS, curve(), price), spread, places=10)

    def test_spread_dv01_is_price_change_for_one_bp(self):
        r = curve_risk(FLOWS, curve(), 0.01)
        half = (curve_risk(FLOWS, curve(), 0.00995).price - curve_risk(FLOWS, curve(), 0.01005).price)
        self.assertAlmostEqual(r.dv01, half, places=8)

    def test_dated_bond(self):
        bond, settle = DatedBond(100, 0.03, date(2031, 3, 15)), date(2026, 12, 21)
        flows = dated_flows(bond, settle)
        c = bootstrap([(Bond(100, 0.03, 10, 2).cashflows(), 100)])
        s = z_spread(flows, c, bond.dirty_price(settle, 0.04))
        self.assertAlmostEqual(curve_risk(flows, c, s).price, bond.dirty_price(settle, 0.04), places=8)

    def test_invalid_price(self):
        with self.assertRaises(ValueError):
            z_spread(FLOWS, curve(), 0)
