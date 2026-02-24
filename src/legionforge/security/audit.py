from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path


@dataclass(slots=True)
class AuditRecord:
    event_type: str
    body: dict[str, object]


class ImmutableAuditLog:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS audit_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    prev_hash TEXT,
                    curr_hash TEXT NOT NULL
                )
                """
            )

    def append(self, record: AuditRecord) -> str:
        payload = json.dumps(record.body, sort_keys=True)
        ts = datetime.now(UTC).isoformat()
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("SELECT curr_hash FROM audit_log ORDER BY id DESC LIMIT 1")
            row = cursor.fetchone()
            prev_hash = row[0] if row else "GENESIS"
            curr_hash = hashlib.sha256(f"{ts}|{record.event_type}|{payload}|{prev_hash}".encode()).hexdigest()
            conn.execute(
                "INSERT INTO audit_log(ts, event_type, payload, prev_hash, curr_hash) VALUES (?, ?, ?, ?, ?)",
                (ts, record.event_type, payload, prev_hash, curr_hash),
            )
            conn.commit()
        return curr_hash
