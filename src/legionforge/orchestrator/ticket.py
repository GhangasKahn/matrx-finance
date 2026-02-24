from __future__ import annotations

import uuid
from pathlib import Path

from legionforge.models.state import Ticket, TicketEvent, TicketStatus


class TicketTrail:
    def __init__(self, out_dir: Path) -> None:
        self.out_dir = out_dir
        self.out_dir.mkdir(parents=True, exist_ok=True)

    def create(self, directive: str) -> Ticket:
        ticket = Ticket(id=str(uuid.uuid4()), directive=directive)
        self._persist(ticket)
        return ticket

    def event(self, ticket: Ticket, stage: str, detail: str, **data: object) -> Ticket:
        ticket.events.append(TicketEvent(stage=stage, detail=detail, data=dict(data)))
        self._persist(ticket)
        return ticket

    def set_status(self, ticket: Ticket, status: TicketStatus) -> Ticket:
        ticket.status = status
        self._persist(ticket)
        return ticket

    def _persist(self, ticket: Ticket) -> None:
        path = self.out_dir / f"{ticket.id}.json"
        path.write_text(ticket.model_dump_json(indent=2), encoding="utf-8")
