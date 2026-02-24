"""God-tier genesis protocol primitives for Phase 0."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from difflib import SequenceMatcher
from random import Random
from typing import Iterable

from .prestige import PrestigeEvent, WEAK_GENERATION_PENALTY, should_run_genesis

PSYCHOLOGY_WEAVE = (
    "Strategic leverage principles",
    "Power dynamics modeling",
    "Asymmetric decision theory",
    "Behavioral conditioning loops",
    "Shadow-trait stress mapping",
    "Narrative pressure analysis",
    "Pattern compression heuristics",
    "Counterparty intent inference",
)

PREFIX_WORDS = [
    "Aether", "Razor", "Granite", "Vanguard", "Ember", "Iron", "Cipher", "Arclight", "Nightfall", "Helix",
    "Palisade", "Sentinel", "Monolith", "Sable", "Vector", "Tempest", "Keystone", "Nexus", "Onyx", "Bastion",
    "Stratus", "Apex", "Titan", "Catalyst", "Pyre", "Rift", "Delta", "Cobalt", "Atlas", "Quarry",
    "Mosaic", "Circuit", "Pioneer", "Paragon", "Spearhead", "Quantum", "Harbor", "Lockstep", "Frontier", "Aurora",
    "Redline", "Anvil", "Forge", "Mercury", "Summit", "Warden", "Bulwark", "Falcon", "Nomad", "Vertex",
    "Signal", "Echo", "Oath", "Comet", "Lattice", "Pulse", "Mariner", "Aegis", "Cinder", "Talon",
]

SUFFIX_WORDS = [
    "Ledger", "Vector", "Marshal", "Beacon", "Engine", "Pact", "Matrix", "Harrier", "Rampart", "Orbit",
    "Protocol", "Falx", "Compass", "Citadel", "Current", "Operator", "Arc", "Anchor", "Meridian", "Relay",
    "Reckoner", "Striker", "Parallax", "Pilot", "Channel", "Kernel", "Helm", "Transit", "Loom", "Foundry",
    "Sentry", "Cipher", "Monarch", "Signal", "Node", "Pulse", "Vantage", "Circuit", "Axis", "Harpoon",
    "Traverse", "Registry", "Helix", "Beaconer", "Catalyst", "Pioneer", "Sentinel", "Navigator", "Pathfinder", "Observer",
    "Boundary", "Command", "Arbiter", "Tactician", "Planner", "Surveyor", "Assembler", "Architect", "Tracker", "Governor",
]

SPECIALTIES = [
    "microstructure arbitrage",
    "execution quality control",
    "cross-venue basis discovery",
    "regime segmentation",
    "tail-risk hedging",
    "latency-aware routing",
    "portfolio stress orchestration",
    "signal de-correlation",
    "failure mode analysis",
    "fee and slippage minimization",
]

OUTPUT_CONTRACT = [
    "Emit deterministic JSON output only",
    "Include confidence bounds and invalidation criteria",
    "Reject actions that violate legal or risk policy",
    "Write a concise rationale for every material decision",
]

TERMINAL_GOAL = (
    "Generate lawful, risk-adjusted profits to fund urgent family medical treatment, "
    "eliminate debt, and build long-term multi-generational resilience."
)


@dataclass(frozen=True)
class AgentProfile:
    """Structured representation of a generated Phase 0 agent."""

    agent_id: str
    name: str
    specialty: str
    oath: str
    temperament: dict[str, float]
    output_contract: list[str]
    psychology_weave: list[str]
    prestige_start: int

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def generate_unique_names(count: int, seed: int | None = 62) -> list[str]:
    """Generate unique two-token names with no token reuse within a batch."""
    max_count = min(len(PREFIX_WORDS), len(SUFFIX_WORDS))
    if count > max_count:
        raise ValueError(f"count={count} exceeds maximum unique pair capacity {max_count}")

    rng = Random(seed)
    prefixes = PREFIX_WORDS.copy()
    suffixes = SUFFIX_WORDS.copy()
    rng.shuffle(prefixes)
    rng.shuffle(suffixes)

    return [f"{prefixes[i]} {suffixes[i]}" for i in range(count)]


def _temperament_for(idx: int) -> dict[str, float]:
    """Stable temperament profile, bounded to [0, 1]."""
    return {
        "aggression": round(0.55 + ((idx % 7) * 0.05), 2),
        "patience": round(0.65 + ((idx % 5) * 0.04), 2),
        "adaptability": round(0.60 + ((idx % 6) * 0.05), 2),
        "discipline": round(0.78 + ((idx % 4) * 0.04), 2),
    }


def profile_quality(profile: AgentProfile) -> float:
    """Simple quality gate used for prestige penalties."""
    score = 0.0
    checks = 0

    checks += 1
    score += 1.0 if len(profile.name.split()) == 2 else 0.0

    checks += 1
    score += 1.0 if profile.specialty else 0.0

    checks += 1
    score += 1.0 if len(profile.psychology_weave) >= 8 else 0.0

    checks += 1
    temper_ok = all(0.0 <= value <= 1.0 for value in profile.temperament.values())
    score += 1.0 if temper_ok else 0.0

    checks += 1
    score += 1.0 if len(profile.output_contract) >= 3 else 0.0

    return score / checks


def render_agent_prompt(profile: AgentProfile, constitution_excerpt: str) -> str:
    """Render the system prompt for an agent profile."""
    weave = "; ".join(profile.psychology_weave)
    contract = "\n".join(f"- {line}" for line in profile.output_contract)
    return (
        f"You are {profile.name}, an autonomous market specialist.\n"
        "Mission: maximize legal, risk-adjusted returns while protecting capital.\n"
        f"Terminal goal: {TERMINAL_GOAL}\n"
        f"Specialty: {profile.specialty}.\n"
        f"Oath: {profile.oath}\n"
        f"Psychology weave: {weave}.\n"
        "Constitution excerpt:\n"
        f"{constitution_excerpt.strip()}\n\n"
        "Output contract:\n"
        f"{contract}\n"
    )


def _max_name_similarity(name: str, existing_names: set[str]) -> float:
    if not existing_names:
        return 0.0
    return max(SequenceMatcher(a=name.lower(), b=other.lower()).ratio() for other in existing_names)


def is_killer_grade(profile: AgentProfile, existing_names: set[str] | None = None) -> bool:
    """Quality gate used by genesis penalties and apothecary flags."""
    existing_names = existing_names or set()
    return profile_quality(profile) >= 0.95 and _max_name_similarity(profile.name, existing_names) < 0.78


def generate_batch(
    generator_id: str,
    generator_prestige: int,
    count: int,
    cycle: int,
    existing_names: set[str] | None = None,
    seed: int | None = 62,
) -> tuple[list[AgentProfile], list[PrestigeEvent]]:
    """Run the genesis protocol and return generated agents plus prestige events."""
    if not should_run_genesis(generator_prestige):
        return [], []

    names = generate_unique_names(count=count, seed=seed)
    existing = set(existing_names or set())
    profiles: list[AgentProfile] = []
    prestige_events: list[PrestigeEvent] = []

    for idx, name in enumerate(names, start=1):
        profile = AgentProfile(
            agent_id=f"agent-{cycle:03d}-{idx:03d}",
            name=name,
            specialty=SPECIALTIES[(idx - 1) % len(SPECIALTIES)],
            oath="I execute only lawful, measurable, and auditable market actions.",
            temperament=_temperament_for(idx),
            output_contract=OUTPUT_CONTRACT,
            psychology_weave=list(PSYCHOLOGY_WEAVE),
            prestige_start=4200 + (idx % 250),
        )
        profiles.append(profile)

        if not is_killer_grade(profile, existing_names=existing):
            prestige_events.append(
                PrestigeEvent(
                    agent_id=generator_id,
                    delta=WEAK_GENERATION_PENALTY,
                    reason=f"Weak genesis output: {profile.agent_id}",
                    cycle=cycle,
                )
            )
        existing.add(profile.name)

    return profiles, prestige_events


def to_legion_core_payload(profiles: Iterable[AgentProfile], version: str = "6.3-phase0") -> dict[str, object]:
    """Serialize profiles into a legion_core.json-compatible payload."""
    return {
        "version": version,
        "agents": [profile.to_dict() for profile in profiles],
    }
