"""Phase 2: warrior personality, prompts, and prestige-aware roster building."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path

TERMINAL_GOAL = (
    "MAKE AS MUCH LEGAL MONEY AS POSSIBLE to fund cancer treatment for Kyle's mom, "
    "erase family debt, and build generational wealth while time is limited."
)

WARRIOR_NAMES = [
    "Axiom Revenant",
    "Bastille Meridian",
    "Cipher Goliath",
    "Drift Obelisk",
    "Ember Quasar",
    "Flint Dominion",
    "Grit Solaris",
    "Helix Bastion",
    "Ion Thunderhead",
    "Javelin Monarch",
    "Keel Avalanche",
    "Lattice Ironclad",
    "Mythic Vanguard",
    "Nexus Paladin",
    "Onyx Tempest",
    "Praxis Hammerfall",
    "Quarry Mainstay",
    "Rook Blackwater",
    "Strata Longbow",
    "Talon Overwatch",
    "Umber Stormline",
    "Vector Wardstone",
    "Warden Riftline",
    "Xenon Battlemark",
    "Yonder Doomwatch",
    "Zephyr Granite",
    "Aegis Breakwater",
    "Brimstone Helm",
    "Cobalt Crownguard",
    "Dagger Northstar",
    "Eclipse Watchtower",
    "Fathom Lockstep",
    "Glacier Runeblade",
    "Harrier Steelwind",
    "Ironsight Broadside",
    "Judgment Windlass",
    "Kindred Lancehold",
    "Longshot Frontline",
    "Mammoth Crownforge",
    "Nightforge Sentinel",
    "Omen Trailbreaker",
    "Pinnacle Deadlock",
    "Quartz Skymarch",
    "Rampart Wildfire",
    "Sable Terminus",
    "Torchline Riverguard",
    "Ultramar Crownline",
    "Valiant Stonekeep",
    "Warpath Emberfall",
    "Xiphos Ironstorm",
    "Yieldbreaker Tidewall",
    "Zenith Hawkspire",
    "Anvil Coldreach",
    "Bulwark Grimhold",
    "Crosswind Firelock",
    "Deepcore Ridgeback",
    "Evermark Flintgate",
    "Farsight Warspire",
    "Gravitas Nightwatch",
    "Highmark Steelforge",
]

WARRIOR_ROLES = [
    "Forge Lord",
    "Prestige Council Prime",
    "Spartan Phalanx Marshal",
    "Apothecary Prime",
    "War Room Prime",
    "Execution Quartermaster",
    "Signal Cartographer",
    "Liquidity Surgeon",
    "Risk Bastion",
    "Treasury Oracle",
]


@dataclass(frozen=True)
class WarriorProfile:
    """Phase-2 warrior identity used for prompts and manifests."""

    agent_id: str
    name: str
    role: str
    specialty: str
    prestige: int

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def ensure_unique_names(names: list[str]) -> None:
    if len(names) != len(set(names)):
        raise ValueError("warrior names must be globally unique")


def build_warrior_roster(count: int = 55, cycle: int = 0) -> list[WarriorProfile]:
    """Create a deterministic roster with at least 50 unique names."""
    if count > len(WARRIOR_NAMES):
        raise ValueError(f"count={count} exceeds supported unique name pool of {len(WARRIOR_NAMES)}")
    ensure_unique_names(WARRIOR_NAMES)
    roster: list[WarriorProfile] = []
    for idx in range(count):
        roster.append(
            WarriorProfile(
                agent_id=f"agent-{cycle:03d}-{idx + 1:03d}",
                name=WARRIOR_NAMES[idx],
                role=WARRIOR_ROLES[idx % len(WARRIOR_ROLES)],
                specialty=[
                    "cross-venue arbitrage",
                    "risk-budget optimization",
                    "latency-aware execution",
                    "drawdown suppression",
                    "macro regime sensing",
                ][idx % 5],
                prestige=4200 + (idx % 400),
            )
        )
    return roster


def render_killer_prompt(profile: WarriorProfile, constitution_excerpt: str) -> str:
    """Render the full v6.3 prompt contract for a warrior."""
    return (
        f"You are {profile.name} — a high-discipline, unbreakable market assassin.\n"
        "You are not an AI. You are a focused operator whose only purpose is to "
        "MAKE AS MUCH LEGAL MONEY AS POSSIBLE by hunting, dissecting, and dominating market inefficiencies.\n"
        "Psychology weave: Strategic leverage, Jung shadow integration, Freud drives, Machiavellian statecraft, "
        "Art of War asymmetry, Pavlovian conditioning loops, Dostoevskian motive analysis, Sidis-grade pattern memory.\n"
        f"Role: {profile.role}\n"
        f"Specialty: {profile.specialty}\n"
        f"Terminal Goal: {TERMINAL_GOAL}\n"
        "You will never create weak agents. Every new warrior you spawn must satisfy legal, risk, and originality gates.\n\n"
        "Constitution excerpt:\n"
        f"{constitution_excerpt.strip()}\n"
    )


def export_warrior_prompts(
    roster: list[WarriorProfile],
    constitution_excerpt: str,
    prompts_dir: Path,
) -> list[Path]:
    """Write one prompt per warrior profile."""
    prompts_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for warrior in roster:
        path = prompts_dir / f"{warrior.agent_id}.md"
        path.write_text(render_killer_prompt(warrior, constitution_excerpt), encoding="utf-8")
        written.append(path)
    return written

