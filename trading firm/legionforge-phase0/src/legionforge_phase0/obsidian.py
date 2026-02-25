"""Obsidian markdown export and query utilities for daily attested telemetry."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from .security import AttestationEnvelope


@dataclass(frozen=True)
class DailyTelemetry:
    """Minimal daily telemetry block exposed to read-only observer."""

    date: str
    pnl_net: float
    pnl_gross: float
    drawdown: float
    evolution_log: list[str]


@dataclass(frozen=True)
class VaultQueryResult:
    """Evidence that the decision path queried the Obsidian vault first."""

    decision_id: str
    symbol: str
    matched_notes: list[str]
    excerpts: list[str]
    dataview_query: str

    def to_dict(self) -> dict[str, object]:
        return {
            "decision_id": self.decision_id,
            "symbol": self.symbol,
            "matched_notes": self.matched_notes,
            "excerpts": self.excerpts,
            "dataview_query": self.dataview_query,
        }


def render_daily_markdown(telemetry: DailyTelemetry, envelope: AttestationEnvelope) -> str:
    """Generate the markdown document for Obsidian ingestion."""
    evolution = "\n".join(f"- {entry}" for entry in telemetry.evolution_log)
    return (
        f"# {telemetry.date} LegionForge Daily Report\n\n"
        "## PnL\n"
        f"- Net PnL: {telemetry.pnl_net:.2f}\n"
        f"- Gross PnL: {telemetry.pnl_gross:.2f}\n"
        f"- Drawdown: {telemetry.drawdown:.2f}\n\n"
        "## Evolution Log\n"
        f"{evolution}\n\n"
        "## Attestation\n"
        f"- Measurement: `{envelope.measurement}`\n"
        f"- Nonce: `{envelope.nonce}`\n"
        f"- Timestamp UTC: `{envelope.timestamp_utc}`\n"
        f"- Signature: `{envelope.signature}`\n"
    )


def write_daily_note(path: Path, telemetry: DailyTelemetry, envelope: AttestationEnvelope) -> Path:
    """Write markdown output and return created path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_daily_markdown(telemetry, envelope), encoding="utf-8")
    return path


def build_mermaid_map(date: str, key_topics: list[str]) -> str:
    """Create a deterministic Mermaid mind map used in Obsidian graph workflows."""
    nodes = "\n".join(
        f'    topic_{idx}["{topic}"] --> objective["Legal Profit Objective"]'
        for idx, topic in enumerate(key_topics, start=1)
    )
    return (
        "```mermaid\n"
        "flowchart LR\n"
        '    daily["Daily Vault ' + date + '"] --> objective["Legal Profit Objective"]\n'
        f"{nodes}\n"
        "```\n"
    )


def render_knowledge_hub(date: str, key_topics: list[str]) -> str:
    """Render an Obsidian note with Dataview query and bidirectional links."""
    topic_links = "\n".join(f"- [[{date}/{topic}]]" for topic in key_topics)
    return (
        f"# {date} Knowledge Hub\n\n"
        "## Strategy Graph\n"
        f"{build_mermaid_map(date, key_topics)}\n"
        "## Bidirectional Links\n"
        f"{topic_links}\n\n"
        "## Dataview\n"
        "```dataview\n"
        "TABLE file.ctime as Created, file.mtime as Updated\n"
        f'FROM "{date}"\n'
        "SORT file.mtime DESC\n"
        "```\n"
    )


def write_obsidian_vault(vault_root: Path, date: str, key_topics: list[str], daily_note: str) -> list[Path]:
    """Write a full daily Obsidian vault slice with strategy graph and links."""
    day_dir = vault_root / date
    day_dir.mkdir(parents=True, exist_ok=True)

    written: list[Path] = []
    daily_path = day_dir / "Daily Report.md"
    daily_path.write_text(daily_note, encoding="utf-8")
    written.append(daily_path)

    hub_path = day_dir / "Knowledge Hub.md"
    hub_path.write_text(render_knowledge_hub(date=date, key_topics=key_topics), encoding="utf-8")
    written.append(hub_path)

    for topic in key_topics:
        topic_path = day_dir / f"{topic}.md"
        topic_path.write_text(
            (
                f"# {topic}\n\n"
                f"Parent: [[{date}/Knowledge Hub]]\n"
                "Status: active\n"
            ),
            encoding="utf-8",
        )
        written.append(topic_path)

    return written


def run_dataview_query(vault_root: Path, query: str, max_hits: int = 50) -> list[str]:
    """
    Lightweight Dataview-style query helper.

    This does not execute Obsidian plugins; it provides deterministic filtering for CI/runtime checks.
    """
    normalized = query.lower()
    hits: list[str] = []
    for note_path in sorted(vault_root.rglob("*.md")):
        content = note_path.read_text(encoding="utf-8").lower()
        if normalized in content:
            hits.append(str(note_path))
        if len(hits) >= max_hits:
            break
    return hits


def query_vault_for_symbol(
    vault_root: Path,
    symbol: str,
    required_topics: list[str] | None = None,
    max_excerpts: int = 5,
    include_decision_traces: bool = False,
) -> VaultQueryResult:
    """Collect note evidence required before an execution decision."""
    required_topics = required_topics or []
    symbol_upper = symbol.upper()
    dataview_query = f'LIST FROM "" WHERE contains(upper(string(file.content)), "{symbol_upper}")'
    dataview_hits = run_dataview_query(vault_root, symbol_upper)
    matches: list[str] = []
    excerpts: list[str] = []

    for path in sorted(vault_root.rglob("*.md")):
        if not include_decision_traces and "Decision Traces" in path.parts:
            continue
        text = path.read_text(encoding="utf-8")
        content_upper = text.upper()
        topic_hit = all(topic.upper() in content_upper for topic in required_topics) if required_topics else True
        symbol_hit = symbol_upper in content_upper
        dataview_hit = str(path) in dataview_hits
        if symbol_hit or topic_hit or dataview_hit:
            matches.append(str(path))
            excerpt_line = next((line for line in text.splitlines() if symbol_upper in line.upper()), "")
            if not excerpt_line and required_topics:
                excerpt_line = next(
                    (line for line in text.splitlines() if any(topic.lower() in line.lower() for topic in required_topics)),
                    "",
                )
            excerpts.append(excerpt_line[:200] if excerpt_line else f"Matched note: {path.name}")
        if len(excerpts) >= max_excerpts:
            break

    if not matches:
        raise RuntimeError(f"vault query produced no evidence for symbol={symbol}")

    digest_material = f"{symbol}|{dataview_query}|{'|'.join(matches)}|{'|'.join(excerpts)}"
    decision_id = sha256(digest_material.encode("utf-8")).hexdigest()[:16]
    return VaultQueryResult(
        decision_id=decision_id,
        symbol=symbol,
        matched_notes=matches,
        excerpts=excerpts,
        dataview_query=dataview_query,
    )


def write_decision_trace(vault_root: Path, date: str, query_result: VaultQueryResult, decision_summary: str) -> Path:
    """Record per-decision trace evidence for post-trade autopsies."""
    trace_dir = vault_root / date / "Decision Traces"
    trace_dir.mkdir(parents=True, exist_ok=True)
    trace_path = trace_dir / f"{query_result.decision_id}.md"
    excerpts = "\n".join(f"- {item}" for item in query_result.excerpts)
    notes = "\n".join(f"- {item}" for item in query_result.matched_notes)
    trace_path.write_text(
        (
            f"# Decision Trace {query_result.decision_id}\n\n"
            f"- Symbol: {query_result.symbol}\n"
            f"- Summary: {decision_summary}\n"
            f"- Dataview Query: `{query_result.dataview_query}`\n\n"
            "## Vault Evidence\n"
            f"{notes}\n\n"
            "## Excerpts\n"
            f"{excerpts}\n"
        ),
        encoding="utf-8",
    )
    return trace_path
