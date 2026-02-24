from __future__ import annotations

from dataclasses import dataclass
from math import pi, sqrt


@dataclass(slots=True, frozen=True)
class AxisResonanceProfile:
    axis: str
    moving_mass_kg: float
    stiffness_n_per_m: float
    damping_ratio: float
    min_freq_hz: float
    max_freq_hz: float


@dataclass(slots=True, frozen=True)
class PoleZeroNotch:
    natural_frequency_hz: float
    damped_frequency_hz: float
    quality_factor: float
    zero_rad_s: float
    pole_real_rad_s: float
    pole_imag_rad_s: float


@dataclass(slots=True, frozen=True)
class Neptune4ProStockModel:
    """
    Software-only baseline estimate for stock Neptune 4 Pro dynamics.

    These values are intentionally explicit and tunable.
    """

    x_moving_mass_kg: float = 0.78
    y_bed_mass_kg: float = 1.45
    x_baseline_freq_hz: float = 52.0
    y_baseline_freq_hz: float = 38.0
    default_damping_ratio: float = 0.05

    def to_axis_profiles(self) -> tuple[AxisResonanceProfile, AxisResonanceProfile]:
        x_k = equivalent_stiffness_from_frequency(self.x_baseline_freq_hz, self.x_moving_mass_kg)
        y_k = equivalent_stiffness_from_frequency(self.y_baseline_freq_hz, self.y_bed_mass_kg)
        x = AxisResonanceProfile(
            axis="x",
            moving_mass_kg=self.x_moving_mass_kg,
            stiffness_n_per_m=x_k,
            damping_ratio=self.default_damping_ratio,
            min_freq_hz=20.0,
            max_freq_hz=90.0,
        )
        y = AxisResonanceProfile(
            axis="y",
            moving_mass_kg=self.y_bed_mass_kg,
            stiffness_n_per_m=y_k,
            damping_ratio=self.default_damping_ratio,
            min_freq_hz=15.0,
            max_freq_hz=80.0,
        )
        return x, y


@dataclass(slots=True, frozen=True)
class DynamicShaperConfig:
    y_axis: AxisResonanceProfile
    x_axis: AxisResonanceProfile | None = None
    z_max_mm: float = 225.0
    estimated_print_mass_at_z_max_kg: float = 0.35
    max_freq_step_hz_per_update: float = 1.25
    min_update_interval_s: float = 1.5
    shaper_type: str = "mzv"
    confidence_margin_hz: float = 0.0


def _validate_positive(name: str, value: float) -> None:
    if value <= 0.0:
        raise ValueError(f"{name} must be positive")


def natural_frequency_hz(stiffness_n_per_m: float, moving_mass_kg: float) -> float:
    _validate_positive("stiffness_n_per_m", stiffness_n_per_m)
    _validate_positive("moving_mass_kg", moving_mass_kg)
    return sqrt(stiffness_n_per_m / moving_mass_kg) / (2.0 * pi)


def damped_frequency_hz(stiffness_n_per_m: float, moving_mass_kg: float, damping_ratio: float) -> float:
    if damping_ratio < 0.0 or damping_ratio >= 1.0:
        raise ValueError("damping_ratio must be in [0, 1)")
    fn = natural_frequency_hz(stiffness_n_per_m, moving_mass_kg)
    return fn * sqrt(max(1e-12, 1.0 - damping_ratio * damping_ratio))


def equivalent_stiffness_from_frequency(target_frequency_hz: float, moving_mass_kg: float) -> float:
    _validate_positive("target_frequency_hz", target_frequency_hz)
    _validate_positive("moving_mass_kg", moving_mass_kg)
    return (2.0 * pi * target_frequency_hz) ** 2 * moving_mass_kg


def pole_zero_cancellation(profile: AxisResonanceProfile, extra_mass_kg: float = 0.0) -> PoleZeroNotch:
    if extra_mass_kg < 0.0:
        raise ValueError("extra_mass_kg must be >= 0")
    mass = profile.moving_mass_kg + extra_mass_kg
    fn = natural_frequency_hz(profile.stiffness_n_per_m, mass)
    fd = damped_frequency_hz(profile.stiffness_n_per_m, mass, profile.damping_ratio)
    w_n = 2.0 * pi * fn
    w_d = 2.0 * pi * fd
    q = 1.0 / (2.0 * max(profile.damping_ratio, 1e-6))
    return PoleZeroNotch(
        natural_frequency_hz=fn,
        damped_frequency_hz=fd,
        quality_factor=q,
        zero_rad_s=w_n,
        pole_real_rad_s=-profile.damping_ratio * w_n,
        pole_imag_rad_s=w_d,
    )


def clamp_frequency(profile: AxisResonanceProfile, frequency_hz: float, margin_hz: float = 0.0) -> float:
    low = profile.min_freq_hz + max(0.0, margin_hz)
    high = profile.max_freq_hz - max(0.0, margin_hz)
    if low > high:
        raise ValueError("invalid clamp range after applying margin")
    return min(high, max(low, frequency_hz))


def estimate_print_mass_from_z(
    z_height_mm: float,
    z_max_mm: float,
    full_height_print_mass_kg: float,
) -> float:
    _validate_positive("z_max_mm", z_max_mm)
    if full_height_print_mass_kg < 0.0:
        raise ValueError("full_height_print_mass_kg must be >= 0")
    z_clamped = min(z_max_mm, max(0.0, z_height_mm))
    fraction = z_clamped / z_max_mm
    return fraction * full_height_print_mass_kg


class DynamicInputShaperController:
    def __init__(self, config: DynamicShaperConfig) -> None:
        self.config = config
        self._last_update_s: float | None = None
        self._last_freq_y_hz: float | None = None
        self._last_freq_x_hz: float | None = None

    def target_frequency_y_hz(self, z_height_mm: float) -> float:
        extra_mass = estimate_print_mass_from_z(
            z_height_mm=z_height_mm,
            z_max_mm=self.config.z_max_mm,
            full_height_print_mass_kg=self.config.estimated_print_mass_at_z_max_kg,
        )
        notch = pole_zero_cancellation(self.config.y_axis, extra_mass_kg=extra_mass)
        return clamp_frequency(
            self.config.y_axis,
            notch.natural_frequency_hz,
            margin_hz=self.config.confidence_margin_hz,
        )

    def target_frequency_x_hz(self) -> float | None:
        if self.config.x_axis is None:
            return None
        notch = pole_zero_cancellation(self.config.x_axis, extra_mass_kg=0.0)
        return clamp_frequency(
            self.config.x_axis,
            notch.natural_frequency_hz,
            margin_hz=self.config.confidence_margin_hz,
        )

    def step(
        self,
        now_s: float,
        z_height_mm: float,
    ) -> tuple[float | None, float | None]:
        if self._last_update_s is not None:
            dt = now_s - self._last_update_s
            if dt < self.config.min_update_interval_s:
                return None, None

        target_y = self.target_frequency_y_hz(z_height_mm)
        target_x = self.target_frequency_x_hz()
        next_y = self._bounded_step(self._last_freq_y_hz, target_y)
        next_x = self._bounded_step(self._last_freq_x_hz, target_x) if target_x is not None else None

        self._last_update_s = now_s
        self._last_freq_y_hz = next_y
        self._last_freq_x_hz = next_x
        return next_x, next_y

    def build_set_input_shaper_command(self, x_freq_hz: float | None, y_freq_hz: float | None) -> str:
        parts = [f"SET_INPUT_SHAPER SHAPER_TYPE={self.config.shaper_type}"]
        if x_freq_hz is not None:
            parts.append(f"SHAPER_FREQ_X={x_freq_hz:.3f}")
        if y_freq_hz is not None:
            parts.append(f"SHAPER_FREQ_Y={y_freq_hz:.3f}")
        return " ".join(parts)

    def _bounded_step(self, previous: float | None, target: float) -> float:
        if previous is None:
            return target
        max_step = self.config.max_freq_step_hz_per_update
        delta = target - previous
        if delta > max_step:
            return previous + max_step
        if delta < -max_step:
            return previous - max_step
        return target
