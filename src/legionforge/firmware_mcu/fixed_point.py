from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar


@dataclass(slots=True, frozen=True)
class Q16_16:
    """
    Deterministic fixed-point primitive for MCU-grade math paths.
    """

    raw: int
    SCALE: ClassVar[int] = 1 << 16

    @classmethod
    def from_float(cls, value: float) -> Q16_16:
        return cls(int(round(value * cls.SCALE)))

    @classmethod
    def from_int(cls, value: int) -> Q16_16:
        return cls(value * cls.SCALE)

    def to_float(self) -> float:
        return self.raw / self.SCALE

    def to_int_floor(self) -> int:
        return self.raw // self.SCALE

    def __add__(self, other: Q16_16) -> Q16_16:
        return Q16_16(self.raw + other.raw)

    def __sub__(self, other: Q16_16) -> Q16_16:
        return Q16_16(self.raw - other.raw)

    def __mul__(self, other: Q16_16) -> Q16_16:
        return Q16_16((self.raw * other.raw) // self.SCALE)

    def __truediv__(self, other: Q16_16) -> Q16_16:
        if other.raw == 0:
            raise ZeroDivisionError("Q16_16 divide by zero")
        return Q16_16((self.raw * self.SCALE) // other.raw)

    def clamp(self, low: Q16_16, high: Q16_16) -> Q16_16:
        return Q16_16(min(high.raw, max(low.raw, self.raw)))
