"""Zero curve with continuously compounded rates: interpolation, discounting and bootstrapping."""
from bisect import bisect_left
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from math import exp, fsum, isfinite

from fixed_income.bond import solve_yield
from fixed_income.dated_bond import DatedBond

INTERPOLATIONS = ("linear-zero", "log-linear-df")

Flows = list[tuple[float, float]]  # (time in years, payment in currency)


@dataclass(frozen=True)
class ZeroCurve:
    times: tuple[float, ...]
    zeros: tuple[float, ...]
    interpolation: str = "linear-zero"

    def __post_init__(self):
        if not self.times or len(self.times) != len(self.zeros):
            raise ValueError("Curve needs the same nonzero number of times and zero rates.")
        if not all(isfinite(v) for v in (*self.times, *self.zeros)):
            raise ValueError("Inputs must be finite.")
        if self.times[0] <= 0 or any(b <= a for a, b in zip(self.times, self.times[1:])):
            raise ValueError("Times must be positive and strictly increasing.")
        if self.interpolation not in INTERPOLATIONS:
            raise ValueError(f"Interpolation must be one of {', '.join(INTERPOLATIONS)}.")

    def zero(self, t: float) -> float:
        """Continuously compounded zero rate; flat before the first node, error after the last."""
        if not 0 <= t <= self.times[-1]:
            raise ValueError(f"Time must be between 0 and the last curve node ({self.times[-1]:g}).")
        i = bisect_left(self.times, t)
        if i == 0:
            return self.zeros[0]
        t0, t1 = self.times[i - 1], self.times[i]
        z0, z1 = self.zeros[i - 1], self.zeros[i]
        w = (t - t0) / (t1 - t0)
        if self.interpolation == "linear-zero":
            return (1 - w) * z0 + w * z1
        return ((1 - w) * z0 * t0 + w * z1 * t1) / t  # ln DF = -z * t is linear in t

    def df(self, t: float) -> float:
        return exp(-self.zero(t) * t)

    def forward(self, start: float, end: float) -> float:
        """Continuously compounded forward rate between two times."""
        if end <= start:
            raise ValueError("Forward end must be after start.")
        return (self.zero(end) * end - self.zero(start) * start) / (end - start)

    def present_value(self, flows: Flows) -> float:
        """Currency value today (dirty price) of (time in years, payment) flows."""
        return fsum(amount * self.df(t) for t, amount in flows)


def dated_flows(bond: DatedBond, settlement: date) -> Flows:
    """Bond payments after settlement with time measured as actual days / 365."""
    return [((d - settlement).days / 365, amount) for d, amount in bond.cashflows(settlement)]


def bootstrap(instruments: Iterable[tuple[Flows, float]], interpolation: str = "linear-zero") -> ZeroCurve:
    """Build the curve that reprices every (flows, dirty price) pair, one node per final payment.

    Shortest first: each step keeps the earlier nodes and solves the zero rate at the
    new maturity. Payments between nodes use the curve's own interpolation, so
    maturities need not be evenly spaced.
    """
    times: tuple[float, ...] = ()
    zeros: tuple[float, ...] = ()
    for flows, price in sorted(instruments, key=lambda item: item[0][-1][0]):
        nodes = (*times, flows[-1][0])

        def pv(z: float) -> float:
            return ZeroCurve(nodes, (*zeros, z), interpolation).present_value(flows)

        zeros = (*zeros, solve_yield(pv, price, 1))
        times = nodes
    return ZeroCurve(times, zeros, interpolation)
