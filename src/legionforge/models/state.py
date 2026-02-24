from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class TicketStatus(StrEnum):
    OPEN = "open"
    RUNNING = "running"
    PASSED = "passed"
    FAILED = "failed"


class TicketEvent(BaseModel):
    ts: datetime = Field(default_factory=lambda: datetime.now(UTC))
    stage: str
    detail: str
    data: dict[str, Any] = Field(default_factory=dict)


class Ticket(BaseModel):
    id: str
    directive: str
    status: TicketStatus = TicketStatus.OPEN
    events: list[TicketEvent] = Field(default_factory=list)


class AgentVote(BaseModel):
    agent_id: str
    vote: bool
    rationale: str


class StrategyProposal(BaseModel):
    strategy_id: str
    claim: str
    evidence_commands: list[str]
    counterpoints: list[str] = Field(default_factory=list)
    votes: list[AgentVote] = Field(default_factory=list)


class TradeDecision(BaseModel):
    symbol: str
    side: str
    size: float
    confidence: float
    strategy_id: str
    evidence_hash: str


class RuntimeState(BaseModel):
    cycle_id: str
    mode: str
    proposals: list[StrategyProposal] = Field(default_factory=list)
    selected_decision: TradeDecision | None = None
    artifacts: dict[str, Any] = Field(default_factory=dict)
