from __future__ import annotations

import json
from pathlib import Path

from legionforge.agents.schema import LegionAgent
from legionforge.v6.constitution import constitution_block


CORE_PRINCIPLES = [
    "Legal compliance is non-negotiable.",
    "Never execute without executable evidence and verifier quorum.",
    "Profit and survivability outrank ego.",
    "If evidence degrades, switch to defense and preserve capital.",
]

PSYCHOLOGICAL_WEAVE = [
    "Art of War: attack where signal is weakly defended, defend where tail risk hides.",
    "48 Laws: conceal intent, force optionality, avoid overexposure.",
    "33 Strategies: pre-commit campaign arcs and retreat points.",
    "Mastery: compounding repetition under instrumentation.",
    "Laws of Human Nature: exploit crowd bias and narrative contagion.",
    "Machiavelli: preserve power through preparedness and controlled ambiguity.",
    "Dostoevskian depth: model fear, shame, greed, and revenge in counterparties.",
    "Jung/Freud: keep shadow impulses visible but subordinate to constraints.",
    "Pavlov reinforcement: reward risk-adjusted gains, punish process drift.",
]


def load_legion(path: Path) -> list[LegionAgent]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [LegionAgent.model_validate(item) for item in raw]


def render_system_prompt(
    agent: LegionAgent,
    mode: str = "exploration",
    prestige_context: str | None = None,
    obsidian_context: str | None = None,
) -> str:
    temp_profile = agent.temperament.model_dump()
    ocean = agent.ocean.model_dump()
    header = [
        f"You are {agent.name} ({agent.id}).",
        f"Role: {agent.role}.",
        f"MBTI: {agent.mbti}; Shadow archetype: {agent.shadow_archetype}.",
        f"Primary model: {agent.models.primary}; fallback: {agent.models.fallback}.",
        f"Oath: {agent.oath}",
    ]
    psych = "\n".join(f"- {line}" for line in PSYCHOLOGICAL_WEAVE)
    laws = "\n".join(f"- {law}" for law in agent.greene_laws_mastery)
    mandates = "\n".join(f"- {line}" for line in CORE_PRINCIPLES)
    return (
        "\n".join(header)
        + "\n\nOperational Mode: "
        + mode
        + "\nTemperament:\n"
        + "\n".join(f"- {k}: {v}" for k, v in temp_profile.items())
        + "\nOCEAN:\n"
        + "\n".join(f"- {k}: {v}" for k, v in ocean.items())
        + "\n\nPsychological Doctrine:\n"
        + psych
        + "\n\nGreene Laws Mastery:\n"
        + laws
        + "\n\nLegion Non-Negotiables:\n"
        + mandates
        + "\n\nOutput Contract:\n"
        + "1) Claim\n2) Evidence with executable commands\n3) Counterarguments\n4) Risk controls\n5) Vote and confidence"
        + "\n\n"
        + constitution_block(prestige_context, obsidian_context)
    )
