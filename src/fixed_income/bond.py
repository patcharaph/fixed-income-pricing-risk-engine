"""Regular fixed-rate bond on a coupon date, using periodic compounded YTM."""
from collections.abc import Callable
from dataclasses import dataclass
from math import exp, fsum, isclose, isfinite, log1p


@dataclass(frozen=True)
class Bond:
    face_value: float
    coupon_rate: float
    years: float
    frequency: int = 1

    def __post_init__(self):
        if not all(isfinite(v) for v in (self.face_value, self.coupon_rate, self.years)):
            raise ValueError("Inputs must be finite.")
        if self.face_value <= 0 or self.coupon_rate < 0 or self.years <= 0:
            raise ValueError("Positive face and maturity; nonnegative coupon required.")
        if type(self.frequency) is not int or self.frequency not in (1, 2, 4, 12):
            raise ValueError("Frequency must be 1, 2, 4 or 12.")
        n = self.years * self.frequency
        if n < 1 or not isclose(n, round(n), abs_tol=1e-9, rel_tol=0):
            raise ValueError("Maturity must contain a whole number of coupon periods.")
        if n > 1200:
            raise ValueError("Starter supports at most 1200 coupon periods.")
        if not isfinite(self.face_value * self.coupon_rate):
            raise ValueError("Coupon amount must be finite.")

    @property
    def periods(self) -> int:
        return round(self.years * self.frequency)

    @property
    def coupon(self) -> float:
        return self.face_value * self.coupon_rate / self.frequency

    def cashflows(self) -> list[tuple[float, float]]:
        """Return (time in years, payment in currency)."""
        return [
            (k / self.frequency, self.coupon + (self.face_value if k == self.periods else 0.0))
            for k in range(1, self.periods + 1)
        ]

    def price(self, ytm: float) -> float:
        """Currency price. ytm is annual nominal yield as decimal, compounded at frequency."""
        if not isfinite(ytm) or ytm <= -self.frequency:
            raise ValueError("Yield must be finite and greater than -frequency.")
        log_discount_per_period = -log1p(ytm / self.frequency)
        return fsum(
            amount * exp(k * log_discount_per_period)
            for k, (_, amount) in enumerate(self.cashflows(), start=1)
            if amount != 0
        )

    def price_per_100(self, ytm: float) -> float:
        return 100 * self.price(ytm) / self.face_value

    def yield_to_maturity(self, market_price: float) -> float:
        """Invert a currency price using bisection; returns annual nominal decimal yield."""
        return solve_yield(self.price, market_price, self.frequency)


def solve_yield(price_fn: Callable[[float], float], market_price: float, frequency: int) -> float:
    """Bisection for the yield y > -frequency at which price_fn(y) equals market_price.

    price_fn must be strictly decreasing in y (true for nonnegative cash flows
    with a positive redemption).
    """
    if not isfinite(market_price) or market_price <= 0:
        raise ValueError("Market price must be positive and finite.")

    def pv(rate: float) -> float:
        try:
            return price_fn(rate)
        except OverflowError:
            return float("inf")

    lo, hi = -0.5 * frequency, 0.1
    for _ in range(100):
        if pv(lo) >= market_price:
            break
        new_lo = (lo - frequency) / 2
        if new_lo <= -frequency or new_lo == lo:
            raise ValueError("Market price is outside numerical yield range.")
        lo = new_lo
    else:
        raise ValueError("Unable to bracket yield (lower end).")
    for _ in range(100):
        if pv(hi) <= market_price:
            break
        hi = hi * 2 + 0.1
    else:
        raise ValueError("Unable to bracket yield (upper end).")

    for _ in range(200):
        mid = (lo + hi) / 2
        v = pv(mid)
        if isclose(v, market_price, rel_tol=1e-11, abs_tol=0):
            return mid
        if mid == lo or mid == hi:
            break
        if v > market_price:
            lo = mid
        else:
            hi = mid
    raise ArithmeticError("Yield solver did not converge to requested price tolerance.")
