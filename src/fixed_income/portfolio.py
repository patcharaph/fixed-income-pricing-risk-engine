"""Portfolio of dated bonds: market value, aggregated risk and curve/spread scenarios."""
import csv
from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import date
from math import fsum
from pathlib import Path

from fixed_income.curve import Flows, ZeroCurve, dated_flows
from fixed_income.dated_bond import DatedBond
from fixed_income.risk import Risk, curve_risk, key_rate_durations, shift_curve, z_spread


@dataclass(frozen=True)
class Holding:
    name: str
    flows: Flows
    price: float  # currency dirty price, i.e. market value


@dataclass(frozen=True)
class HoldingRisk:
    holding: Holding
    spread: float  # Z-spread that matches the market price
    risk: Risk  # to a parallel zero curve or spread move
    key_rates: list[tuple[float, float]]  # (node time, key rate duration)


@dataclass(frozen=True)
class Scenario:
    """Instant move, in decimals: zero rates shift by `short` at the first curve node,
    `long` at the last, linearly in time between; every Z-spread moves by `spread`."""
    name: str
    short: float
    long: float
    spread: float = 0.0

    def shifts(self, times: tuple[float, ...]) -> list[float]:
        span = times[-1] - times[0]
        return [self.short + (self.long - self.short) * ((t - times[0]) / span if span else 0) for t in times]


SCENARIOS = (
    Scenario("Rates +100 bp", 0.01, 0.01),
    Scenario("Rates -100 bp", -0.01, -0.01),
    Scenario("Steepener", -0.005, 0.005),
    Scenario("Flattener", 0.005, -0.005),
    Scenario("Spreads +100 bp", 0, 0, 0.01),
    Scenario("Rates and spreads +100 bp", 0.01, 0.01, 0.01),
)


def read_portfolio(path: Path, settlement: date) -> list[Holding]:
    """Read bonds quoted at clean price per 100; see data/synthetic_portfolio.csv for the columns."""
    holdings = []
    with path.open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            bond = DatedBond(float(r["face_value_thb"]), float(r["coupon_rate_decimal"]),
                             date.fromisoformat(r["maturity"]), int(r["frequency"]), r["day_count"])
            clean = float(r["clean_price_per_100"]) * bond.face_value / 100
            holdings.append(Holding(r["bond_id"], dated_flows(bond, settlement), clean + bond.accrued_interest(settlement)))
    return holdings


def holding_risk(holding: Holding, curve: ZeroCurve) -> HoldingRisk:
    spread = z_spread(holding.flows, curve, holding.price)
    return HoldingRisk(holding, spread, curve_risk(holding.flows, curve, spread),
                       key_rate_durations(holding.flows, curve, spread))


def portfolio_risk(risks: Iterable[HoldingRisk]) -> tuple[Risk, list[tuple[float, float]]]:
    """Total market value with value-weighted durations, convexity and key rate durations."""
    risks = list(risks)
    if not risks:
        raise ValueError("Portfolio is empty.")
    value = fsum(h.risk.price for h in risks)

    def weighted(values: Iterable[float]) -> float:
        return fsum(h.risk.price * v for h, v in zip(risks, values)) / value

    total = Risk(value, *(weighted(getattr(h.risk, f) for h in risks) for f in ("macaulay", "duration", "convexity")))
    nodes = [t for t, _ in risks[0].key_rates]
    return total, [(t, weighted(h.key_rates[i][1] for h in risks)) for i, t in enumerate(nodes)]


def scenario_pnl(h: HoldingRisk, curve: ZeroCurve, scenario: Scenario) -> float:
    """Currency gain or loss from full repricing."""
    moved = replace(curve, zeros=tuple(z + s for z, s in zip(curve.zeros, scenario.shifts(curve.times))))
    return shift_curve(moved, h.spread + scenario.spread).present_value(h.holding.flows) - h.holding.price


def scenario_estimate(h: HoldingRisk, scenario: Scenario) -> float:
    """Currency gain or loss from key rate durations plus convexity.

    The convexity term uses the parallel shift with the same first-order effect, so it
    is a true second-order term for parallel moves and an approximation for twists.
    """
    shifts = scenario.shifts(tuple(t for t, _ in h.key_rates))
    first_order = fsum(d * s for (_, d), s in zip(h.key_rates, shifts))
    return h.risk.price_change(first_order / h.risk.duration + scenario.spread)
