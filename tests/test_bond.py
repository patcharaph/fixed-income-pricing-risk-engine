import unittest
from fixed_income.bond import Bond


class BondPricingTests(unittest.TestCase):
    def setUp(self):
        self.bond = Bond(100_000_000, 0.03, 5)

    def test_cashflows(self):
        self.assertEqual(self.bond.cashflows(),
                         [(1, 3_000_000), (2, 3_000_000), (3, 3_000_000),
                          (4, 3_000_000), (5, 103_000_000)])

    def test_hand_calculation(self):
        expected = 3_000_000 * (1 - 1.04**-5) / 0.04 + 100_000_000 / 1.04**5
        self.assertAlmostEqual(self.bond.price(0.04), expected, places=5)

    def test_par(self):
        self.assertAlmostEqual(self.bond.price(0.03), 100_000_000, places=5)

    def test_discount(self):
        self.assertLess(self.bond.price(0.04), self.bond.face_value)

    def test_premium(self):
        self.assertGreater(self.bond.price(0.02), self.bond.face_value)

    def test_price_yield_inverse(self):
        self.assertGreater(self.bond.price(0.02), self.bond.price(0.04))

    def test_per100(self):
        self.assertAlmostEqual(self.bond.price_per_100(0.03), 100.0, places=10)

    def test_zero_coupon(self):
        self.assertAlmostEqual(Bond(100, 0, 5).price(0.04), 100 / 1.04**5, places=10)

    def test_zero_yield(self):
        self.assertAlmostEqual(self.bond.price(0), 115_000_000, places=5)

    def test_semiannual(self):
        bond = Bond(100, 0.03, 5, 2)
        expected = 1.5 * (1 - 1.02**-10) / 0.02 + 100 / 1.02**10
        self.assertEqual(len(bond.cashflows()), 10)
        self.assertEqual(bond.cashflows()[-1], (5, 101.5))
        self.assertAlmostEqual(bond.price(0.04), expected, places=10)

    def test_ytm_roundtrip(self):
        for ytm in (0, 0.03, 0.04, 0.25, -0.01):
            with self.subTest(ytm=ytm):
                self.assertAlmostEqual(self.bond.yield_to_maturity(self.bond.price(ytm)), ytm, places=9)

    def test_ytm_semiannual(self):
        bond = Bond(100, 0.03, 5, 2)
        self.assertAlmostEqual(bond.yield_to_maturity(bond.price(0.04)), 0.04, places=9)

    def test_invalid_face(self):
        with self.assertRaises(ValueError):
            Bond(0, 0.03, 5)

    def test_invalid_period(self):
        with self.assertRaises(ValueError):
            Bond(100, 0.03, 1.25, 2)

    def test_invalid_yield(self):
        with self.assertRaises(ValueError):
            self.bond.price(-1)

    def test_invalid_price(self):
        with self.assertRaises(ValueError):
            self.bond.yield_to_maturity(-5)


if __name__ == "__main__":
    unittest.main()
