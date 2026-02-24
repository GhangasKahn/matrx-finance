from __future__ import annotations

from legionforge.printer.dynamic_z_expansion import (
    DynamicZExpansionCompensator,
    ThermalExpansionConfig,
)
from legionforge.printer.immutable_state_capture import (
    BackupResult,
    run_backup,
    verify_backup_hash,
)
from legionforge.printer.flow_compensation import (
    ExtrusionCompensationConfig,
    MaterialProfile,
    NonNewtonianExtrusionCompensator,
    PETG_PROFILE,
    PLA_PROFILE,
)
from legionforge.printer.postmortem_optimizer import (
    CurrentTune,
    OptimizationResult,
    PID,
    PostMortemAnalyzer,
    PrinterConfigUpdater,
)
from legionforge.printer.omniforge_optimizer import (
    MachineLimits,
    OmniForgePhysicsOptimizer,
    OptimizationInput,
    OptimizationProfile,
)
from legionforge.printer.production_certification import (
    CapabilityCard,
    ProductionCertificationReport,
    ProductionGate,
    ProductionMetrics,
    ProductionThresholds,
    ZeroTrustProductionCertifier,
)
from legionforge.printer.resonance_control import (
    AxisResonanceProfile,
    DynamicInputShaperController,
    DynamicShaperConfig,
    Neptune4ProStockModel,
    PoleZeroNotch,
    damped_frequency_hz,
    estimate_print_mass_from_z,
    natural_frequency_hz,
    pole_zero_cancellation,
)
from legionforge.printer.telemetry_daemon import (
    InMemoryTelemetryBuffer,
    KlippyTelemetryParser,
    KlippyWarRoomDaemon,
    TelemetrySample,
)
from legionforge.printer.runtime_stack_daemon import (
    MoonrakerClient,
    OmniForgeRuntimeConfig,
    OmniForgeRuntimeDaemon,
)

GPRBedMeshModel = GPRConfig = GPRPrediction = ProbePoint = None
try:  # Optional at runtime on constrained hosts that may not have numpy.
    from legionforge.printer.gpr_bed_mesh import (
        GPRBedMeshModel,
        GPRConfig,
        GPRPrediction,
        ProbePoint,
    )
except Exception:  # pragma: no cover - exercised on printer hosts without numpy
    pass

__all__ = [
    "AxisResonanceProfile",
    "BackupResult",
    "CapabilityCard",
    "CurrentTune",
    "DynamicZExpansionCompensator",
    "DynamicInputShaperController",
    "DynamicShaperConfig",
    "ExtrusionCompensationConfig",
    "InMemoryTelemetryBuffer",
    "KlippyTelemetryParser",
    "KlippyWarRoomDaemon",
    "MachineLimits",
    "MaterialProfile",
    "MoonrakerClient",
    "Neptune4ProStockModel",
    "NonNewtonianExtrusionCompensator",
    "OmniForgePhysicsOptimizer",
    "OmniForgeRuntimeConfig",
    "OmniForgeRuntimeDaemon",
    "OptimizationInput",
    "OptimizationProfile",
    "OptimizationResult",
    "PETG_PROFILE",
    "PID",
    "PLA_PROFILE",
    "PoleZeroNotch",
    "PostMortemAnalyzer",
    "PrinterConfigUpdater",
    "ProductionCertificationReport",
    "ProductionGate",
    "ProductionMetrics",
    "ProductionThresholds",
    "TelemetrySample",
    "ThermalExpansionConfig",
    "ZeroTrustProductionCertifier",
    "damped_frequency_hz",
    "estimate_print_mass_from_z",
    "natural_frequency_hz",
    "pole_zero_cancellation",
    "run_backup",
    "verify_backup_hash",
]

if GPRBedMeshModel is not None:
    __all__.extend(["GPRBedMeshModel", "GPRConfig", "GPRPrediction", "ProbePoint"])
