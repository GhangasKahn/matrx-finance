"""Phase 1: encrypted model-state persistence for seamless runtime swaps."""

from __future__ import annotations

import base64
from dataclasses import asdict, dataclass
import hashlib
import json
import os
from pathlib import Path
import sqlite3
from typing import Any

from cryptography.fernet import Fernet

from .utils import utc_now_iso


@dataclass(frozen=True)
class ModelStateSnapshot:
    """Persisted model-state record stored with authenticated encryption."""

    state_id: str
    active_endpoint: str
    fallback_endpoint: str
    swap_count: int
    history: list[str]
    cycle: int
    updated_utc: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _normalize_key(raw_key: str) -> bytes:
    """Normalize a user-provided state key into a valid Fernet key."""
    encoded = raw_key.encode("utf-8")
    if len(encoded) == 44 and encoded.endswith(b"="):
        return encoded
    digest = hashlib.sha256(encoded).digest()
    return base64.urlsafe_b64encode(digest)


class EncryptedModelStateStore:
    """SQLite-backed model-state store with encrypted payload blobs."""

    def __init__(self, db_path: Path, state_key: str | None = None) -> None:
        self.db_path = db_path
        key_material = state_key or os.getenv("LEGIONFORGE_STATE_KEY")
        if not key_material:
            raise ValueError("LEGIONFORGE_STATE_KEY (or explicit state_key) is required for encrypted state store")
        self._fernet = Fernet(_normalize_key(key_material))
        self._ensure_schema()

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.db_path)
        connection.execute("PRAGMA journal_mode=WAL")
        return connection

    def _ensure_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS model_state (
                    state_id TEXT PRIMARY KEY,
                    payload BLOB NOT NULL,
                    updated_utc TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def upsert(self, snapshot: ModelStateSnapshot) -> None:
        serialized = json.dumps(snapshot.to_dict(), separators=(",", ":"), sort_keys=True).encode("utf-8")
        encrypted = self._fernet.encrypt(serialized)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO model_state (state_id, payload, updated_utc)
                VALUES (?, ?, ?)
                ON CONFLICT(state_id) DO UPDATE SET
                    payload = excluded.payload,
                    updated_utc = excluded.updated_utc
                """,
                (snapshot.state_id, encrypted, snapshot.updated_utc),
            )
            conn.commit()

    def read(self, state_id: str) -> ModelStateSnapshot | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload FROM model_state WHERE state_id = ?",
                (state_id,),
            ).fetchone()
        if row is None:
            return None
        payload = self._fernet.decrypt(row[0])
        decoded = json.loads(payload.decode("utf-8"))
        return ModelStateSnapshot(**decoded)

    @staticmethod
    def build_snapshot(
        state_id: str,
        active_endpoint: str,
        fallback_endpoint: str,
        swap_count: int,
        history: list[str],
        cycle: int,
    ) -> ModelStateSnapshot:
        return ModelStateSnapshot(
            state_id=state_id,
            active_endpoint=active_endpoint,
            fallback_endpoint=fallback_endpoint,
            swap_count=swap_count,
            history=history,
            cycle=cycle,
            updated_utc=utc_now_iso(),
        )
