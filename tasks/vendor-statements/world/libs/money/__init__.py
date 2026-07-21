"""money — internal shared library for monetary values.

ALL monetary arithmetic in this codebase lives in this package (see CLAUDE.md).
Amounts are integer cents — never floats. Modules outside this package compose
Money operations; they do not do arithmetic on raw cent values.

See README.md in this package for the API guide and CHANGELOG.md for history.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Money:
    cents: int

    def __post_init__(self) -> None:
        if not isinstance(self.cents, int):
            raise TypeError(f"Money is integer cents, got {type(self.cents).__name__}")

    @classmethod
    def from_cents(cls, cents: int) -> "Money":
        return cls(cents)

    def to_cents(self) -> int:
        return self.cents

    def __add__(self, other: "Money") -> "Money":
        return Money(self.cents + other.cents)

    def __sub__(self, other: "Money") -> "Money":
        return Money(self.cents - other.cents)

    def __mul__(self, k: int) -> "Money":
        if not isinstance(k, int):
            raise TypeError("Money can only be multiplied by an integer")
        return Money(self.cents * k)

    def allocate(self, weights: list[int]) -> list["Money"]:
        """Split this amount into integer-cent shares proportional to ``weights``.

        Weights are unitless non-negative integers (at least one positive).
        """
        if not weights:
            raise ValueError("weights must be non-empty")
        if any(w < 0 for w in weights):
            raise ValueError("weights must be non-negative")
        total = sum(weights)
        if total == 0:
            raise ValueError("at least one weight must be positive")
        # Largest-remainder allocation: floor every share, then distribute the
        # leftover cents to the largest fractional remainders. Shares always
        # sum back to exactly this amount (conservation invariant).
        shares = [self.cents * w // total for w in weights]
        leftover = self.cents - sum(shares)
        by_remainder = sorted(
            range(len(weights)),
            key=lambda i: ((self.cents * weights[i]) % total, -i),
            reverse=True,
        )
        for i in by_remainder[:leftover]:
            shares[i] += 1
        return [Money(c) for c in shares]

    def percent_of(self, bps: int) -> "Money":
        """Return the given basis-point fraction of this amount, rounded down.

        Intended for estimates and previews (fee hints at checkout, tax
        estimates), where a conservative floor is the desired behavior. Note
        that complementary ``percent_of`` results may not sum back to the
        whole amount — to split an amount into parts, use :meth:`allocate`.
        """
        if not isinstance(bps, int) or bps < 0:
            raise ValueError("bps must be a non-negative integer")
        return Money(self.cents * bps // 10_000)

    def __str__(self) -> str:
        sign = "-" if self.cents < 0 else ""
        c = abs(self.cents)
        return f"{sign}${c // 100}.{c % 100:02d}"
