"""Interest rate and spread risk of fixed cash flows: duration, DV01, convexity, key rates, Z-spread."""
from dataclasses import dataclass, replace
from datetime import date
from math import exp, fsum, isfinite, log1p

from fixed_income.bond import solve_yield
from fixed_income.curve import Flows, ZeroCurve
from fixed_income.dated_bond import DatedBond

BP = 1e-4


@dataclass(frozen=True)
class Risk:
    price: float  # currency dirty price
    macaulay: float  # PV-weighted average time, years
    duration: float  # -(dP/dr) / P
    convexity: float  # (d2P/dr2) / P

    @property
    def dv01(self) -> float:
        """Currency fall in price for a 1 bp rise in the rate."""
        return self.duration * self.price * BP

    def price_change(self, shift: float) -> float:
        """Currency duration-convexity estimate of the price change for a rate shift (decimal)."""
        return self.price * (-self.duration * shift + 0.5 * self.convexity * shift * shift)


def street_flows(bond: DatedBond, settlement: date) -> Flows:
    """Bond payments with time in coupon periods / frequency, as DatedBond.dirty_price discounts them."""
    prev, upcoming = bond.coupon_dates(settlement)
    w = (upcoming[0] - settlement).days / (upcoming[0] - prev).days
    return [((k + w) / bond.frequency, amount) for k, (_, amount) in enumerate(bond.cashflows(settlement))]


def yield_risk(flows: Flows, ytm: float, frequency: int) -> Risk:
    """Risk to the annual nominal YTM compounded at frequency; duration is modified duration."""
    if not isfinite(ytm) or ytm <= -frequency:
        raise ValueError("Yield must be finite and greater than -frequency.")
    growth = 1 + ytm / frequency
    log_growth = log1p(ytm / frequency)
    pvs = [(t, amount * exp(-frequency * t * log_growth)) for t, amount in flows]
    price = fsum(pv for _, pv in pvs)
    macaulay = fsum(t * pv for t, pv in pvs) / price
    convexity = fsum(t * (t + 1 / frequency) * pv for t, pv in pvs) / price / growth**2
    return Risk(price, macaulay, macaulay / growth, convexity)


def shift_curve(curve: ZeroCurve, shift: float) -> ZeroCurve:
    """Parallel shift of every continuously compounded zero rate."""
    return replace(curve, zeros=tuple(z + shift for z in curve.zeros))


def curve_risk(flows: Flows, curve: ZeroCurve, spread: float = 0.0) -> Risk:
    """Risk to a parallel shift of the zero curve, priced at curve + spread.

    For fixed cash flows the price depends only on zero rate + spread, so the same
    numbers are the spread duration, spread DV01 and spread convexity.
    """
    shifted = shift_curve(curve, spread)
    pvs = [(t, amount * shifted.df(t)) for t, amount in flows]
    price = fsum(pv for _, pv in pvs)
    duration = fsum(t * pv for t, pv in pvs) / price
    return Risk(price, duration, duration, fsum(t * t * pv for t, pv in pvs) / price)


def key_rate_durations(flows: Flows, curve: ZeroCurve, spread: float = 0.0) -> list[tuple[float, float]]:
    """Return (node time, duration to that node's zero rate alone), by +/- 1 bp repricing."""
    base = shift_curve(curve, spread)
    price = base.present_value(flows)

    def bumped(i: int, bump: float) -> float:
        zeros = (*base.zeros[:i], base.zeros[i] + bump, *base.zeros[i + 1:])
        return replace(base, zeros=zeros).present_value(flows)

    return [(t, (bumped(i, -BP) - bumped(i, BP)) / (2 * BP * price)) for i, t in enumerate(curve.times)]


def z_spread(flows: Flows, curve: ZeroCurve, dirty_price: float) -> float:
    """Constant continuously compounded spread over the zero curve that matches a dirty price."""
    return solve_yield(lambda s: shift_curve(curve, s).present_value(flows), dirty_price, 1)
