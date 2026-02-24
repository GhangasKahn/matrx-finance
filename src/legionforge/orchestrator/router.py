from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class SpecialistTask:
    role: str
    objective: str
    payload: dict[str, object]


class TaskRouter:
    """Routes directives to specialist roles in the enforced hierarchy."""

    ROLE_MAP = {
        "research": "Morpheus",
        "execution": "MrRobot",
        "risk": "Accountant",
        "repair": "MacGyver",
    }

    def route(self, objective: str, payload: dict[str, object]) -> SpecialistTask:
        normalized = objective.lower()
        if "risk" in normalized or "drawdown" in normalized:
            role = self.ROLE_MAP["risk"]
        elif "fix" in normalized or "heal" in normalized:
            role = self.ROLE_MAP["repair"]
        elif "trade" in normalized or "execute" in normalized:
            role = self.ROLE_MAP["execution"]
        else:
            role = self.ROLE_MAP["research"]
        return SpecialistTask(role=role, objective=objective, payload=payload)
