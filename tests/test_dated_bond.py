import unittest
from datetime import date

from fixed_income.bond import Bond
from fixed_income.dated_bond import DAY_COUNTS, DatedBond, add_months, days_30_360

# 3% semiannual, maturity 15 Mar 2031. Settlement 21 Dec 2026 sits 97 days into
# the 181-day period 15 Sep 2026 -> 15 Mar 2027, with 9 coupons still to come.
MATURITY = date(2031, 3, 15)
SETTLE = date(2026, 12, 21)
PREV = date(2026, 9, 15)


def bond(day_count="ACT/ACT-ICMA", maturity=MATURITY, frequency=2):
    return DatedBond(100, 0.03, maturity, frequency, day_count)


class ScheduleTests(unittest.TestCase):
    def test_prev_and_next(self):
        prev, upcoming = bond().coupon_dates(SETTLE)
        self.assertEqual(prev, PREV)
        self.assertEqual(upcoming[0], date(2027, 3, 15))
        self.assertEqual(upcoming[-1], MATURITY)
        self.assertEqual(len(upcoming), 9)

    def test_cashflows(self):
        flows = bond().cashflows(SETTLE)
        self.assertEqual(flows[0], (date(2027, 3, 15), 1.5))
        self.assertEqual(flows[-1], (MATURITY, 101.5))

    def test_coupon_on_settlement_goes_to_seller(self):
        prev, upcoming = bond().coupon_dates(PREV)
        self.assertEqual(prev, PREV)
        self.assertEqual(upcoming[0], date(2027, 3, 15))

    def test_end_of_month_maturity(self):
        prev, upcoming = bond(maturity=date(2029, 2, 28)).coupon_dates(date(2028, 12, 1))
        self.assertEqual(prev, date(2028, 8, 31))
        self.assertEqual(upcoming[0], date(2029, 2, 28))

    def test_day_30_not_lost_in_february(self):
        prev, upcoming = bond(maturity=date(2030, 8, 30)).coupon_dates(date(2029, 9, 15))
        self.assertEqual(prev, date(2029, 8, 30))
        self.assertEqual(upcoming[0], date(2030, 2, 28))

    def test_add_months(self):
        self.assertEqual(add_months(date(2026, 1, 31), 1), date(2026, 2, 28))
        self.assertEqual(add_months(date(2026, 2, 28), 1, end_of_month=True), date(2026, 3, 31))
        self.assertEqual(add_months(date(2026, 3, 15), -6), date(2025, 9, 15))


class AccruedInterestTests(unittest.TestCase):
    def test_hand_values(self):
        expected = {
            "ACT/ACT-ICMA": 1.5 * 97 / 181,
            "ACT/365F": 3 * 97 / 365,
            "ACT/360": 3 * 97 / 360,
            "30/360": 3 * 96 / 360,  # 3 months * 30 + (21 - 15) = 96 days
        }
        for dc, value in expected.items():
            with self.subTest(day_count=dc):
                self.assertAlmostEqual(bond(dc).accrued_interest(SETTLE), value, places=12)

    def test_zero_on_coupon_date(self):
        for dc in DAY_COUNTS:
            with self.subTest(day_count=dc):
                self.assertEqual(bond(dc).accrued_interest(PREV), 0)

    def test_30_360_rules(self):
        self.assertEqual(days_30_360(date(2026, 1, 31), date(2026, 3, 31)), 60)
        self.assertEqual(days_30_360(date(2026, 2, 28), date(2026, 3, 31)), 33)
        self.assertEqual(days_30_360(date(2026, 9, 15), date(2026, 12, 21)), 96)


class PriceTests(unittest.TestCase):
    def test_coupon_date_matches_p0401_bond(self):
        on_date = Bond(100, 0.03, 4.5, 2).price(0.04)
        for dc in DAY_COUNTS:
            with self.subTest(day_count=dc):
                self.assertAlmostEqual(bond(dc).dirty_price(PREV, 0.04), on_date, places=10)
                self.assertAlmostEqual(bond(dc).clean_price(PREV, 0.04), on_date, places=10)

    def test_dirty_grows_from_last_coupon_date(self):
        # Rolling the coupon-date price forward 97 of 181 days at the periodic yield.
        expected = Bond(100, 0.03, 4.5, 2).price(0.04) * 1.02 ** (97 / 181)
        self.assertAlmostEqual(bond().dirty_price(SETTLE, 0.04), expected, places=10)

    def test_clean_is_dirty_minus_accrued(self):
        b = bond()
        self.assertAlmostEqual(
            b.clean_price(SETTLE, 0.04),
            b.dirty_price(SETTLE, 0.04) - b.accrued_interest(SETTLE), places=12)

    def test_dirty_drops_by_coupon_clean_does_not(self):
        b, before, on = bond(), date(2027, 3, 14), date(2027, 3, 15)
        # The day before, the 1.5 coupon is still owed and everything is 1 of 181 days further away.
        expected_before = (1.5 + b.dirty_price(on, 0.04)) * 1.02 ** (-1 / 181)
        self.assertAlmostEqual(b.dirty_price(before, 0.04), expected_before, places=10)
        self.assertAlmostEqual(b.clean_price(before, 0.04), b.clean_price(on, 0.04), delta=0.01)

    def test_yield_roundtrip_from_clean(self):
        for dc in DAY_COUNTS:
            for ytm in (0.0, 0.03, 0.04, 0.12, -0.005):
                with self.subTest(day_count=dc, ytm=ytm):
                    b = bond(dc)
                    self.assertAlmostEqual(b.yield_from_clean(SETTLE, b.clean_price(SETTLE, ytm)), ytm, places=9)

    def test_zero_coupon_has_no_accrued(self):
        b = DatedBond(100, 0, MATURITY, 2)
        self.assertEqual(b.accrued_interest(SETTLE), 0)
        self.assertAlmostEqual(b.dirty_price(SETTLE, 0.04), 100 / 1.02 ** (8 + 84 / 181), places=10)


class ValidationTests(unittest.TestCase):
    def test_settlement_at_or_after_maturity(self):
        with self.assertRaises(ValueError):
            bond().accrued_interest(MATURITY)

    def test_unknown_day_count(self):
        with self.assertRaises(ValueError):
            bond("ACT/ACT-ISDA")

    def test_bad_frequency(self):
        with self.assertRaises(ValueError):
            bond(frequency=3)

    def test_bad_yield(self):
        with self.assertRaises(ValueError):
            bond().dirty_price(SETTLE, -2)

    def test_bad_clean_price(self):
        with self.assertRaises(ValueError):
            bond().yield_from_clean(SETTLE, -5)


if __name__ == "__main__":
    unittest.main()
