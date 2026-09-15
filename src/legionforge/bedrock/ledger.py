"""An append-only, balanced quantity journal for local statement imports.

SQLite is the local research implementation, not a production broker/order store.
Cash settlement, custody reconciliation and corporate-action interpretation are
explicit upstream responsibilities; this module cannot authorize an order.
"""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, localcontext
from pathlib import Path

from .values import (
    ValidationError,
    age_seconds,
    amount,
    canonical,
    decimal_text,
    digest,
    fields,
    identifier,
    load_json,
    timestamp,
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (version INTEGER PRIMARY KEY);
CREATE TABLE IF NOT EXISTS sources (
    sha256 TEXT PRIMARY KEY, raw BLOB NOT NULL, imported_at TEXT NOT NULL,
    source_ref TEXT NOT NULL, data_mode TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS accounts (
    account_id TEXT PRIMARY KEY, in_scope INTEGER NOT NULL CHECK(in_scope IN (0,1))
);
CREATE TABLE IF NOT EXISTS coverage (
    account_id TEXT NOT NULL REFERENCES accounts(account_id),
    as_of TEXT NOT NULL, available_at TEXT NOT NULL, status TEXT NOT NULL,
    source_sha256 TEXT NOT NULL REFERENCES sources(sha256),
    PRIMARY KEY(account_id, as_of, available_at)
);
CREATE TABLE IF NOT EXISTS events (
    event_id TEXT PRIMARY KEY, event_time TEXT NOT NULL, available_at TEXT NOT NULL,
    kind TEXT NOT NULL, content_hash TEXT NOT NULL,
    source_sha256 TEXT NOT NULL REFERENCES sources(sha256)
);
CREATE TABLE IF NOT EXISTS postings (
    event_id TEXT NOT NULL REFERENCES events(event_id), ordinal INTEGER NOT NULL,
    account_id TEXT NOT NULL REFERENCES accounts(account_id),
    instrument_id TEXT NOT NULL, quantity TEXT NOT NULL,
    PRIMARY KEY(event_id, ordinal)
);
CREATE INDEX IF NOT EXISTS events_time ON events(event_time, available_at);
CREATE TABLE IF NOT EXISTS source_files (
    source_sha256 TEXT NOT NULL REFERENCES sources(sha256), name TEXT NOT NULL,
    sha256 TEXT NOT NULL, raw BLOB NOT NULL, PRIMARY KEY(source_sha256, name)
);
CREATE TABLE IF NOT EXISTS reconciliations (
    bundle_sha256 TEXT PRIMARY KEY, source_sha256 TEXT NOT NULL REFERENCES sources(sha256),
    report TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS coverage_windows (
    account_id TEXT NOT NULL REFERENCES accounts(account_id), start_at TEXT NOT NULL,
    end_at TEXT NOT NULL, available_at TEXT NOT NULL,
    source_sha256 TEXT NOT NULL REFERENCES sources(sha256),
    PRIMARY KEY(account_id, start_at, end_at, available_at)
);
CREATE TABLE IF NOT EXISTS event_reversals (
    original_event_id TEXT PRIMARY KEY REFERENCES events(event_id),
    reversal_event_id TEXT UNIQUE NOT NULL REFERENCES events(event_id)
);
"""


@dataclass(frozen=True)
class ReconciliationEvidence:
    bundle_sha256: str
    files: dict[str, bytes]
    start_at: str
    end_at: str
    available_at: str
    opening: dict[str, dict[str, str]]
    closing: dict[str, dict[str, str]]
    seed_accounts: frozenset[str]
    report: dict


def book_balances(conn: sqlite3.Connection, account: str, at: str, known_at: str) -> dict:
    result = defaultdict(Decimal)
    with localcontext() as ctx:
        ctx.prec = 60
        for instrument, qty in conn.execute(
            "SELECT p.instrument_id,p.quantity FROM postings p JOIN events e USING(event_id) "
            "WHERE p.account_id=? AND e.event_time<=? AND e.available_at<=?",
            (account, at, known_at),
        ):
            result[instrument] += Decimal(qty)
    return {i: q for i, q in result.items() if q}


def check_balances(conn, expected, at, known_at, seed_accounts=frozenset()):
    for account, balances in expected.items():
        exists = conn.execute("SELECT 1 FROM accounts WHERE account_id=?", (account,)).fetchone()
        if account in seed_accounts:
            if exists:
                raise ValidationError("Account appeared during normalization; rerun reconciliation")
            continue
        actual = book_balances(conn, account, at, known_at)
        target = {i: amount(q) for i, q in balances.items() if amount(q)}
        if not exists or actual != target:
            raise ValidationError(f"Journal balance differs from statement for {account} at {at}")


class Ledger:
    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as conn:
            conn.executescript(SCHEMA)
            versions = conn.execute("SELECT version FROM meta").fetchall()
            if not versions:
                conn.execute("INSERT OR IGNORE INTO meta VALUES (1)")
            elif versions != [(1,)]:
                raise ValidationError("Unsupported ledger schema version")
            for table in (
                "sources",
                "accounts",
                "coverage",
                "events",
                "postings",
                "source_files",
                "reconciliations",
                "coverage_windows",
                "event_reversals",
            ):
                for operation in ("UPDATE", "DELETE"):
                    conn.execute(
                        f"CREATE TRIGGER IF NOT EXISTS immutable_{table}_{operation} "
                        f"BEFORE {operation} ON {table} BEGIN "
                        "SELECT RAISE(ABORT, 'append-only journal'); END"
                    )

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path, timeout=10)
        conn.execute("PRAGMA foreign_keys=ON")
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def import_bytes(self, raw: bytes, *, evidence: ReconciliationEvidence | None = None) -> dict:
        payload = load_json(raw)
        fields(
            payload, {"schema_version", "data_mode", "source_ref", "accounts", "coverage", "events"}
        )
        if type(payload["schema_version"]) is not int or payload["schema_version"] != 1:
            raise ValidationError("Expected statement schema_version 1")
        if any(not isinstance(payload[key], list) for key in ("accounts", "coverage", "events")):
            raise ValidationError("accounts, coverage and events must be arrays")
        if payload.get("data_mode") not in ("statement", "contract_fixture"):
            raise ValidationError("data_mode must be statement or contract_fixture")
        if not isinstance(payload.get("source_ref"), str) or not payload["source_ref"].strip():
            raise ValidationError("source_ref is required")
        sha = digest(raw)
        # All account/coverage/event changes and raw source bytes commit together.
        with self.connection() as conn, localcontext() as ctx:
            ctx.prec = 60
            conn.execute("BEGIN IMMEDIATE")
            if evidence is not None:
                old = conn.execute(
                    "SELECT source_sha256 FROM reconciliations WHERE bundle_sha256=?",
                    (evidence.bundle_sha256,),
                ).fetchone()
                if old:
                    return {"status": "already_imported", "source_sha256": old[0], "new_events": 0}
                check_balances(
                    conn,
                    evidence.opening,
                    evidence.start_at,
                    evidence.available_at,
                    evidence.seed_accounts,
                )
            if conn.execute("SELECT 1 FROM sources WHERE sha256=?", (sha,)).fetchone():
                return {"status": "already_imported", "source_sha256": sha, "new_events": 0}
            prior_modes = {r[0] for r in conn.execute("SELECT DISTINCT data_mode FROM sources")}
            if prior_modes and prior_modes != {payload["data_mode"]}:
                raise ValidationError("Fixture and statement sources require separate databases")
            conn.execute(
                "INSERT INTO sources VALUES (?, ?, ?, ?, ?)",
                (
                    sha,
                    raw,
                    timestamp(datetime.now(UTC).isoformat()),
                    payload["source_ref"],
                    payload["data_mode"],
                ),
            )
            for row in payload.get("accounts", []):
                fields(row, {"account_id", "in_scope"})
                key = identifier(row["account_id"])
                if type(row["in_scope"]) is not bool:
                    raise ValidationError("in_scope must be a boolean")
                existing = conn.execute(
                    "SELECT in_scope FROM accounts WHERE account_id=?", (key,)
                ).fetchone()
                if existing is not None and existing[0] != row["in_scope"]:
                    raise ValidationError(
                        "Account scope is immutable; migrate the portfolio explicitly"
                    )
                conn.execute("INSERT OR IGNORE INTO accounts VALUES (?, ?)", (key, row["in_scope"]))
            accounts = dict(conn.execute("SELECT account_id, in_scope FROM accounts"))
            for row in payload.get("coverage", []):
                fields(row, {"account_id", "as_of", "available_at", "status"})
                key = identifier(row["account_id"])
                at, available = timestamp(row["as_of"]), timestamp(row["available_at"])
                status = row["status"]
                if key not in accounts or not accounts[key]:
                    raise ValidationError("Coverage must refer to an in-scope account")
                if status not in ("complete", "partial", "unknown") or available < at:
                    raise ValidationError("Invalid coverage status or chronology")
                old = conn.execute(
                    "SELECT status FROM coverage WHERE account_id=? AND as_of=? AND available_at=?",
                    (key, at, available),
                ).fetchone()
                if old and old[0] != status:
                    raise ValidationError("Conflicting coverage revision; use a later available_at")
                conn.execute(
                    "INSERT OR IGNORE INTO coverage VALUES (?, ?, ?, ?, ?)",
                    (key, at, available, status, sha),
                )
            count = 0
            for row in payload.get("events", []):
                fields(row, {"event_id", "event_time", "available_at", "kind", "postings"})
                if not isinstance(row["postings"], list):
                    raise ValidationError("postings must be an array")
                key = identifier(row["event_id"])
                at, available = timestamp(row["event_time"]), timestamp(row["available_at"])
                kind = row["kind"]
                if (
                    kind
                    not in (
                        "opening",
                        "deposit",
                        "withdrawal",
                        "transfer",
                        "trade",
                        "fee",
                        "dividend",
                        "split",
                        "correction",
                    )
                    or available < at
                ):
                    raise ValidationError("Invalid event kind or chronology")
                postings, totals, scoped = [], defaultdict(Decimal), defaultdict(Decimal)
                for posting in row["postings"]:
                    fields(posting, {"account_id", "instrument_id", "quantity"})
                    account = identifier(posting["account_id"])
                    instrument = identifier(posting["instrument_id"])
                    qty = amount(posting["quantity"])
                    if account not in accounts or qty == 0:
                        raise ValidationError(
                            "Posting requires a known account and nonzero quantity"
                        )
                    postings.append((account, instrument, decimal_text(qty)))
                    totals[instrument] += qty
                    if accounts[account]:
                        scoped[instrument] += qty
                if len(postings) < 2 or any(totals.values()):
                    raise ValidationError("Every event must balance to zero in each instrument")
                if kind == "transfer" and (
                    any(scoped.values()) or any(not accounts[p[0]] for p in postings)
                ):
                    raise ValidationError(
                        "Internal transfers must remain fully within portfolio scope"
                    )
                if kind in ("deposit", "withdrawal"):
                    if any(q for instrument, q in scoped.items() if instrument != "cash:USD"):
                        raise ValidationError("External flows currently support USD cash only")
                    flow = scoped["cash:USD"]
                    if (kind == "deposit" and flow <= 0) or (kind == "withdrawal" and flow >= 0):
                        raise ValidationError("External flow direction does not match postings")
                content_hash = digest(canonical([key, at, available, kind, postings]).encode())
                old = conn.execute(
                    "SELECT content_hash FROM events WHERE event_id=?", (key,)
                ).fetchone()
                if old:
                    if old[0] != content_hash:
                        raise ValidationError(
                            f"Conflicting event_id: {key}; append a correcting event"
                        )
                    continue
                conn.execute(
                    "INSERT INTO events VALUES (?, ?, ?, ?, ?, ?)",
                    (key, at, available, kind, content_hash, sha),
                )
                conn.executemany(
                    "INSERT INTO postings VALUES (?, ?, ?, ?, ?)",
                    [(key, i, *p) for i, p in enumerate(postings)],
                )
                count += 1
            if evidence is not None:
                check_balances(conn, evidence.closing, evidence.end_at, evidence.available_at)
                conn.executemany(
                    "INSERT INTO source_files VALUES (?, ?, ?, ?)",
                    [(sha, name, digest(data), data) for name, data in evidence.files.items()],
                )
                conn.execute(
                    "INSERT INTO reconciliations VALUES (?, ?, ?)",
                    (
                        evidence.bundle_sha256,
                        sha,
                        canonical(
                            {
                                **evidence.report,
                                "import_status": "imported",
                                "journal_source_sha256": sha,
                            }
                        ),
                    ),
                )
                conn.executemany(
                    "INSERT INTO event_reversals VALUES (?, ?)",
                    evidence.report.get("reversal_links", {}).items(),
                )
                conn.executemany(
                    "INSERT INTO coverage_windows VALUES (?, ?, ?, ?, ?)",
                    [
                        (a, evidence.start_at, evidence.end_at, evidence.available_at, sha)
                        for a in evidence.closing
                    ],
                )
        return {"status": "imported", "source_sha256": sha, "new_events": count}

    def snapshot(
        self,
        at: str,
        marks: list[dict],
        *,
        known_at: str | None = None,
        max_price_age_seconds: int = 300,
    ) -> dict:
        at = timestamp(at)
        known_at = timestamp(known_at or at)
        if known_at < at or max_price_age_seconds < 0:
            raise ValidationError(
                "known_at must be >= valuation time; price age must be nonnegative"
            )
        with self.connection() as conn, localcontext() as ctx:
            ctx.prec = 60
            # A consistent read across all tables even if another import commits.
            conn.execute("BEGIN")
            accounts = [
                r[0]
                for r in conn.execute(
                    "SELECT account_id FROM accounts WHERE in_scope=1 ORDER BY account_id"
                )
            ]
            coverage = {}
            for account in accounts:
                row = conn.execute(
                    "SELECT status, source_sha256 FROM ("
                    "SELECT status,source_sha256,available_at FROM coverage WHERE account_id=? "
                    "AND as_of=? AND available_at<=? UNION ALL "
                    "SELECT 'complete',source_sha256,available_at FROM coverage_windows "
                    "WHERE account_id=? AND start_at<=? AND end_at>=? AND available_at<=?) "
                    "ORDER BY available_at DESC, status DESC LIMIT 1",
                    (account, at, known_at, account, at, at, known_at),
                ).fetchone()
                coverage[account] = {
                    "status": row[0] if row else "unknown",
                    "source_sha256": row[1] if row else None,
                }
            holdings = defaultdict(Decimal)
            sources = set()
            external_flow = Decimal(0)
            rows = conn.execute(
                "SELECT p.account_id,p.instrument_id,p.quantity,e.source_sha256,e.kind "
                "FROM postings p JOIN events e USING(event_id) "
                "JOIN accounts a USING(account_id) WHERE a.in_scope=1 "
                "AND e.event_time<=? AND e.available_at<=? ORDER BY e.event_time,e.event_id,p.ordinal",
                (at, known_at),
            )
            for account, instrument, quantity, sha, kind in rows:
                qty = Decimal(quantity)
                holdings[(account, instrument)] += qty
                sources.add(sha)
                if instrument == "cash:USD" and kind in ("deposit", "withdrawal"):
                    external_flow += qty
            modes = [r[0] for r in conn.execute("SELECT DISTINCT data_mode FROM sources")]
            state_id = digest(
                canonical(
                    [r[0] for r in conn.execute("SELECT sha256 FROM sources ORDER BY sha256")]
                ).encode()
            )
        prices: dict[str, tuple[str, Decimal, str]] = {}
        if not isinstance(marks, list):
            raise ValidationError("marks must be an array")
        for mark in marks:
            fields(mark, {"instrument_id", "event_time", "available_at", "price_usd", "source_ref"})
            instrument = identifier(mark["instrument_id"])
            when, available = timestamp(mark["event_time"]), timestamp(mark["available_at"])
            price = amount(mark["price_usd"], positive=True)
            if available < when:
                raise ValidationError("A mark cannot be available before its event time")
            if not isinstance(mark.get("source_ref"), str) or not mark["source_ref"].strip():
                raise ValidationError("Mark source_ref is required")
            if (
                when <= at
                and available <= known_at
                and age_seconds(at, when) <= max_price_age_seconds
            ):
                if (
                    instrument in prices
                    and when == prices[instrument][0]
                    and price != prices[instrument][1]
                ):
                    raise ValidationError("Conflicting marks at the same timestamp")
                if instrument not in prices or when > prices[instrument][0]:
                    prices[instrument] = (when, price, mark["source_ref"])
        positions, missing = [], set()
        with localcontext() as ctx:
            ctx.prec = 60
            subtotal = Decimal(0)
            for (account, instrument), quantity in sorted(holdings.items()):
                if not quantity:
                    continue
                mark = prices.get(instrument)
                price = Decimal(1) if instrument == "cash:USD" else mark[1] if mark else None
                value = quantity * price if price is not None else None
                if value is None:
                    missing.add(instrument)
                else:
                    subtotal += value
                positions.append(
                    {
                        "account_id": account,
                        "instrument_id": instrument,
                        "quantity": decimal_text(quantity),
                        "value_usd": decimal_text(value) if value is not None else None,
                        "mark_source": mark[2] if mark else None,
                    }
                )
            complete = bool(accounts) and all(x["status"] == "complete" for x in coverage.values())
            nav = subtotal if complete and not missing else None
            btc = prices.get("crypto:bitcoin")
            return {
                "schema_version": 1,
                "mode": "read_only",
                "live_enabled": False,
                "ledger_state_id": state_id,
                "data_modes": modes,
                "as_of": at,
                "known_at": known_at,
                "coverage": coverage,
                "coverage_is_importer_assertion": True,
                "status": "complete" if nav is not None else "incomplete",
                "nav_usd": decimal_text(nav) if nav is not None else None,
                "nav_btc": decimal_text(nav / btc[1]) if nav is not None and btc else None,
                "known_positions_subtotal_usd": decimal_text(subtotal),
                "missing_or_stale_marks": sorted(missing),
                "btc_mark_available": btc is not None,
                "net_external_flow_usd_since_inception": decimal_text(external_flow),
                "positions": positions,
                "event_source_sha256": sorted(sources),
            }

    def state_id(self) -> str:
        with self.connection() as conn:
            return digest(
                canonical(
                    [r[0] for r in conn.execute("SELECT sha256 FROM sources ORDER BY sha256")]
                ).encode()
            )

    def external_flows(self, start: str, end: str, known_at: str) -> dict[str, str]:
        flows = defaultdict(Decimal)
        with self.connection() as conn, localcontext() as ctx:
            ctx.prec = 60
            for at, qty in conn.execute(
                "SELECT e.event_time,p.quantity FROM events e JOIN postings p USING(event_id) "
                "JOIN accounts a USING(account_id) WHERE a.in_scope=1 AND p.instrument_id='cash:USD' "
                "AND e.kind IN ('deposit','withdrawal') AND e.event_time>? AND e.event_time<=? "
                "AND e.available_at<=?",
                (timestamp(start), timestamp(end), timestamp(known_at)),
            ):
                flows[at] += Decimal(qty)
        # Retain zero-net flow timestamps: flows must still have observed valuations.
        return {at: decimal_text(qty) for at, qty in sorted(flows.items())}
