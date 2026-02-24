from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class AgentModelState:
    agent_id: str
    provider: str
    model: str
    prestige_score: float
    memory_ref: str
    performance_ref: str


class ModelStateStore:
    """SQLite-backed state allowing model swaps without losing agent state references."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS model_state (
                    agent_id TEXT PRIMARY KEY,
                    provider TEXT NOT NULL,
                    model TEXT NOT NULL,
                    prestige_score REAL NOT NULL,
                    memory_ref TEXT NOT NULL,
                    performance_ref TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def upsert(self, state: AgentModelState) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO model_state(agent_id, provider, model, prestige_score, memory_ref, performance_ref)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(agent_id) DO UPDATE SET
                    provider=excluded.provider,
                    model=excluded.model,
                    prestige_score=excluded.prestige_score,
                    memory_ref=excluded.memory_ref,
                    performance_ref=excluded.performance_ref
                """,
                (
                    state.agent_id,
                    state.provider,
                    state.model,
                    state.prestige_score,
                    state.memory_ref,
                    state.performance_ref,
                ),
            )
            conn.commit()

    def get(self, agent_id: str) -> AgentModelState | None:
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT agent_id, provider, model, prestige_score, memory_ref, performance_ref FROM model_state WHERE agent_id=?",
                (agent_id,),
            ).fetchone()
        if not row:
            return None
        return AgentModelState(*row)

    def top_flagships(self, prestige_threshold: float, limit: int) -> list[str]:
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT agent_id FROM model_state
                WHERE prestige_score >= ?
                ORDER BY prestige_score DESC
                LIMIT ?
                """,
                (prestige_threshold, limit),
            ).fetchall()
        return [str(row[0]) for row in rows]
