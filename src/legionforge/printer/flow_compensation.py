from __future__ import annotations

from dataclasses import dataclass
from math import exp, pi


@dataclass(slots=True, frozen=True)
class MaterialProfile:
    name: str
    flow_behavior_index_n: float
    consistency_index_pa_s_n: float
    reference_temp_c: float
    temp_sensitivity_per_c: float


@dataclass(slots=True, frozen=True)
class ExtrusionCompensationConfig:
    nozzle_diameter_mm: float = 0.4
    melt_zone_length_mm: float = 2.0
    reference_volumetric_flow_mm3_s: float = 8.0
    compensation_gain: float = 0.35
    min_factor: float = 0.85
    max_factor: float = 1.20


PLA_PROFILE = MaterialProfile(
    name="PLA",
    flow_behavior_index_n=0.72,
    consistency_index_pa_s_n=1800.0,
    reference_temp_c=210.0,
    temp_sensitivity_per_c=0.028,
)

PETG_PROFILE = MaterialProfile(
    name="PETG",
    flow_behavior_index_n=0.62,
    consistency_index_pa_s_n=2600.0,
    reference_temp_c=240.0,
    temp_sensitivity_per_c=0.024,
)

MATERIAL_LIBRARY: dict[str, MaterialProfile] = {
    "PLA": PLA_PROFILE,
    "PETG": PETG_PROFILE,
}


def _mm_to_m(value_mm: float) -> float:
    return value_mm / 1000.0


def _mm3_s_to_m3_s(value_mm3_s: float) -> float:
    return value_mm3_s * 1e-9


def _clamp(value: float, low: float, high: float) -> float:
    return min(high, max(low, value))


class NonNewtonianExtrusionCompensator:
    """
    Hagen-Poiseuille style pressure model with power-law viscosity correction.

    ΔP = 8 * μ_eff(T, γ) * L * Q / (π * R^4)
    μ_eff = K(T) * γ^(n - 1)
    K(T) = K_ref * exp(-β * (T - T_ref))
    γ ≈ 4Q / (πR^3)
    """

    def __init__(self, config: ExtrusionCompensationConfig | None = None) -> None:
        self.config = config or ExtrusionCompensationConfig()
        self._validate_config()

    def _validate_config(self) -> None:
        cfg = self.config
        if cfg.nozzle_diameter_mm <= 0.0:
            raise ValueError("nozzle_diameter_mm must be positive")
        if cfg.melt_zone_length_mm <= 0.0:
            raise ValueError("melt_zone_length_mm must be positive")
        if cfg.reference_volumetric_flow_mm3_s <= 0.0:
            raise ValueError("reference_volumetric_flow_mm3_s must be positive")
        if cfg.compensation_gain <= 0.0:
            raise ValueError("compensation_gain must be positive")
        if cfg.min_factor <= 0.0 or cfg.max_factor <= 0.0:
            raise ValueError("factor bounds must be positive")
        if cfg.min_factor > cfg.max_factor:
            raise ValueError("min_factor cannot exceed max_factor")

    def material(self, material_name: str) -> MaterialProfile:
        key = material_name.strip().upper()
        if key not in MATERIAL_LIBRARY:
            raise KeyError(f"unsupported material profile: {material_name}")
        return MATERIAL_LIBRARY[key]

    def effective_viscosity_pa_s(
        self,
        nozzle_temp_c: float,
        volumetric_flow_mm3_s: float,
        profile: MaterialProfile,
    ) -> float:
        q_m3_s = _mm3_s_to_m3_s(max(1e-9, volumetric_flow_mm3_s))
        r_m = _mm_to_m(self.config.nozzle_diameter_mm) * 0.5
        shear_rate = max(1e-9, 4.0 * q_m3_s / (pi * r_m**3))

        k_ref = profile.consistency_index_pa_s_n
        n = profile.flow_behavior_index_n
        if n <= 0.0:
            raise ValueError("flow_behavior_index_n must be positive")

        k_t = k_ref * exp(-profile.temp_sensitivity_per_c * (nozzle_temp_c - profile.reference_temp_c))
        return k_t * shear_rate ** (n - 1.0)

    def pressure_drop_pa(
        self,
        nozzle_temp_c: float,
        volumetric_flow_mm3_s: float,
        profile: MaterialProfile,
    ) -> float:
        mu = self.effective_viscosity_pa_s(nozzle_temp_c, volumetric_flow_mm3_s, profile)
        l_m = _mm_to_m(self.config.melt_zone_length_mm)
        r_m = _mm_to_m(self.config.nozzle_diameter_mm) * 0.5
        q_m3_s = _mm3_s_to_m3_s(max(1e-9, volumetric_flow_mm3_s))
        return (8.0 * mu * l_m * q_m3_s) / (pi * r_m**4)

    def extrusion_factor(
        self,
        nozzle_temp_c: float,
        volumetric_flow_mm3_s: float,
        material_name: str,
    ) -> float:
        profile = self.material(material_name)
        p_current = self.pressure_drop_pa(nozzle_temp_c, volumetric_flow_mm3_s, profile)
        p_ref = self.pressure_drop_pa(
            profile.reference_temp_c,
            self.config.reference_volumetric_flow_mm3_s,
            profile,
        )
        ratio = max(1e-9, p_current / max(1e-9, p_ref))
        raw = ratio ** self.config.compensation_gain
        return _clamp(raw, self.config.min_factor, self.config.max_factor)

    def gcode_m221_command(
        self,
        nozzle_temp_c: float,
        volumetric_flow_mm3_s: float,
        material_name: str,
    ) -> str:
        factor = self.extrusion_factor(nozzle_temp_c, volumetric_flow_mm3_s, material_name)
        percent = round(factor * 100.0, 2)
        return f"M221 S{percent:.2f}"
