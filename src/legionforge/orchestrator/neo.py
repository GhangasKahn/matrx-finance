from __future__ import annotations

from pathlib import Path

from legionforge.execution.command_runner import CommandRunner
from legionforge.models.state import TicketStatus
from legionforge.orchestrator.router import TaskRouter
from legionforge.orchestrator.ticket import TicketTrail


class NeoOrchestrator:
    """Single execution authority for LegionForge directives."""

    def __init__(self, repo_root: Path) -> None:
        self.repo_root = repo_root
        self.runner = CommandRunner(repo_root)
        self.router = TaskRouter()
        self.tickets = TicketTrail(repo_root / "artifacts" / "tickets")

    def execute_directive(self, objective: str, payload: dict[str, object]) -> dict[str, object]:
        ticket = self.tickets.create(objective)
        self.tickets.event(ticket, "route", "routing to specialist", objective=objective)
        task = self.router.route(objective, payload)
        self.tickets.event(ticket, "routed", "specialist selected", role=task.role)
        self.tickets.set_status(ticket, TicketStatus.RUNNING)

        command = (
            f"echo specialist:{task.role} objective:{task.objective.replace(' ', '_')}"
        )
        proof = self.runner.run(command)
        self.tickets.event(ticket, "executed", "specialist objective executed", stdout=proof.stdout.strip())
        self.tickets.set_status(ticket, TicketStatus.PASSED)
        return {
            "ticket_id": ticket.id,
            "role": task.role,
            "stdout": proof.stdout.strip(),
        }
