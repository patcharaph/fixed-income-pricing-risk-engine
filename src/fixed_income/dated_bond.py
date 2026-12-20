"""Fixed-rate bond priced on any settlement date: coupon schedule, accrued interest, clean/dirty price."""
from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from math import exp, fsum, isfinite, log1p

from fixed_income.bond import solve_yield

DAY_COUNTS = ("ACT/ACT-ICMA", "ACT/365F", "ACT/360", "30/360")


def add_months(d: date, months: int, end_of_month: bool = False) -> date:
    """Shift d by whole months; clamp to month end, or force month end if end_of_month."""
    years, month0 = divmod(d.month - 1 + months, 12)
    year, month = d.year + years, month0 + 1
    last = monthrange(year, month)[1]
    return date(year, month, last if end_of_month else min(d.day, last))


def days_30_360(start: date, end: date) -> int:
    """30/360 bond basis: start day 31 -> 30; end day 31 -> 30 only when start day is 30 or 31."""
    d1 = min(start.day, 30)
    d2 = 30 if end.day == 31 and d1 == 30 else end.day
    return 360 * (end.year - start.year) + 30 * (end.month - start.month) + d2 - d1


@dataclass(frozen=True)
class DatedBond:
    face_value: float
    coupon_rate: float
    maturity: date
    frequency: int = 2
    day_count: str = "ACT/ACT-ICMA"

    def __post_init__(self):
        if not all(isfinite(v) for v in (self.face_value, self.coupon_rate)):
            raise ValueError("Inputs must be finite.")
        if self.face_value <= 0 or self.coupon_rate < 0:
            raise ValueError("Positive face and nonnegative coupon required.")
        if not isinstance(self.maturity, date):
            raise ValueError("Maturity must be a date.")
        if type(self.frequency) is not int or self.frequency not in (1, 2, 4, 12):
            raise ValueError("Frequency must be 1, 2, 4 or 12.")
        if self.day_count not in DAY_COUNTS:
            raise ValueError(f"Day count must be one of {', '.join(DAY_COUNTS)}.")

    @property
    def coupon(self) -> float:
        return self.face_value * self.coupon_rate / self.frequency

    def coupon_dates(self, settlement: date) -> tuple[date, list[date]]:
        """Return (last coupon date on or before settlement, coupon dates after settlement).

        Dates roll back from maturity in steps of 12/frequency months. If maturity
        falls on a month end, every coupon date does too. A coupon paid on the
        settlement date belongs to the seller, so it is not in the second list.
        """
        if settlement >= self.maturity:
            raise ValueError("Settlement must be before maturity.")
        step = 12 // self.frequency
        eom = self.maturity.day == monthrange(self.maturity.year, self.maturity.month)[1]
        upcoming = []
        k = 0
        while True:
            # Always shift from maturity itself so day 31 is not lost to a short month.
            d = add_months(self.maturity, -k * step, eom)
            if d <= settlement:
                return d, upcoming[::-1]
            upcoming.append(d)
            k += 1

    def cashflows(self, settlement: date) -> list[tuple[date, float]]:
        """Return (payment date, amount) for every payment after settlement."""
        _, upcoming = self.coupon_dates(settlement)
        return [(d, self.coupon + (self.face_value if d == self.maturity else 0.0)) for d in upcoming]

    def accrued_interest(self, settlement: date) -> float:
        """Currency accrued interest from the last coupon date to settlement."""
        prev, upcoming = self.coupon_dates(settlement)
        days = (settlement - prev).days
        annual = self.face_value * self.coupon_rate
        if self.day_count == "ACT/ACT-ICMA":
            return self.coupon * days / (upcoming[0] - prev).days
        if self.day_count == "ACT/365F":
            return annual * days / 365
        if self.day_count == "ACT/360":
            return annual * days / 360
        return annual * days_30_360(prev, settlement) / 360

    def dirty_price(self, settlement: date, ytm: float) -> float:
        """Currency full price: sum of CF / (1 + y/m)^(k + w), k = 0, 1, ...

        w = actual days from settlement to next coupon / actual days in the
        current coupon period, whatever the accrued-interest day count.
        """
        if not isfinite(ytm) or ytm <= -self.frequency:
            raise ValueError("Yield must be finite and greater than -frequency.")
        prev, upcoming = self.coupon_dates(settlement)
        w = (upcoming[0] - settlement).days / (upcoming[0] - prev).days
        log_discount_per_period = -log1p(ytm / self.frequency)
        return fsum(
            amount * exp((k + w) * log_discount_per_period)
            for k, (_, amount) in enumerate(self.cashflows(settlement))
            if amount != 0
        )

    def clean_price(self, settlement: date, ytm: float) -> float:
        """Currency quoted price: dirty price minus accrued interest."""
        return self.dirty_price(settlement, ytm) - self.accrued_interest(settlement)

    def yield_from_clean(self, settlement: date, clean_price: float) -> float:
        """Annual nominal yield implied by a currency clean price."""
        dirty = clean_price + self.accrued_interest(settlement)
        return solve_yield(lambda y: self.dirty_price(settlement, y), dirty, self.frequency)
