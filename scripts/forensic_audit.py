#!/usr/bin/env python3
from __future__ import annotations

r"""
   ____  __  __ _   _ ___ _____ ___  ____   ____ _____
  / __ \|  \/  | \ | |_ _|  ___/ _ \|  _ \ / ___| ____|
 | |  | | |\/| |  \| || || |_ | | | | |_) | |  _|  _|
 | |__| | |  | | |\  || ||  _|| |_| |  _ <| |_| | |___
  \____/|_|  |_|_| \_|___|_|   \___/|_| \_\\____|_____|

  REPO FORENSIC AUDIT ENGINE :: LINE-BY-LINE SCAN
"""

import argparse
import hashlib
import json
import re
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Iterable


EXCLUDED_DIRS = {
    ".git",
    ".next",
    ".pytest_cache",
    ".ruff_cache",
    "__pycache__",
    "node_modules",
    "venv",
    ".venv",
    "dist",
    "build",
}

EXCLUDED_SUFFIXES = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".zip",
    ".gz",
    ".tar",
    ".tgz",
    ".pdf",
    ".mp3",
    ".wav",
    ".so",
    ".dylib",
    ".bin",
    ".db",
}


PATTERNS: dict[str, tuple[str, re.Pattern[str]]] = {
    "hardcoded_password_like": (
        "high",
        re.compile(r"(?i)\b(password|passwd|api[_-]?key|secret|token)\b.{0,40}[=:]"),
    ),
    "shell_eval": ("high", re.compile(r"\beval\s*\(")),
    "shell_true_subprocess": ("high", re.compile(r"\bshell\s*=\s*True\b")),
    "exec_dynamic": ("high", re.compile(r"\bexec\s*\(")),
    "todo_fixme": ("low", re.compile(r"(?i)\b(TODO|FIXME|HACK|XXX)\b")),
    "hardcoded_ipv4": ("medium", re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")),
    "unbounded_sleep": ("low", re.compile(r"\btime\.sleep\(\s*\d{2,}\s*\)")),
}


@dataclass(slots=True, frozen=True)
class Finding:
    severity: str
    rule: str
    file: str
    line: int
    evidence: str


@dataclass(slots=True, frozen=True)
class FileRecord:
    path: str
    lines: int
    bytes: int
    sha256: str


def _is_excluded(path: Path, root: Path) -> bool:
    rel = path.relative_to(root)
    for part in rel.parts:
        if part in EXCLUDED_DIRS:
            return True
    if path.suffix.lower() in EXCLUDED_SUFFIXES:
        return True
    return False


def _walk_files(root: Path) -> Iterable[Path]:
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if _is_excluded(path, root):
            continue
        yield path


def _read_lines(path: Path) -> list[str] | None:
    try:
        raw = path.read_bytes()
    except OSError:
        return None
    if b"\x00" in raw:
        return None
    text = raw.decode("utf-8", errors="replace")
    return text.splitlines()


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _scan_file(path: Path, root: Path) -> tuple[FileRecord | None, list[Finding]]:
    lines = _read_lines(path)
    if lines is None:
        return None, []

    findings: list[Finding] = []
    rel = str(path.relative_to(root))
    for i, line in enumerate(lines, start=1):
        for rule, (severity, rx) in PATTERNS.items():
            if rx.search(line):
                findings.append(
                    Finding(
                        severity=severity,
                        rule=rule,
                        file=rel,
                        line=i,
                        evidence=line.strip()[:240],
                    )
                )
    rec = FileRecord(
        path=rel,
        lines=len(lines),
        bytes=path.stat().st_size,
        sha256=_sha256(path),
    )
    return rec, findings


def _severity_rank(sev: str) -> int:
    return {"high": 0, "medium": 1, "low": 2}.get(sev, 3)


def run_audit(root: Path) -> dict[str, object]:
    records: list[FileRecord] = []
    findings: list[Finding] = []
    folder_counts: dict[str, int] = {}

    for path in _walk_files(root):
        rec, file_findings = _scan_file(path, root)
        if rec is None:
            continue
        records.append(rec)
        findings.extend(file_findings)

        top_folder = rec.path.split("/", 1)[0] if "/" in rec.path else "."
        folder_counts[top_folder] = folder_counts.get(top_folder, 0) + 1

    findings.sort(key=lambda x: (_severity_rank(x.severity), x.file, x.line))
    sev_totals = {"high": 0, "medium": 0, "low": 0}
    for item in findings:
        sev_totals[item.severity] = sev_totals.get(item.severity, 0) + 1

    return {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "root": str(root),
        "file_count": len(records),
        "line_count": sum(r.lines for r in records),
        "folder_file_counts": dict(sorted(folder_counts.items(), key=lambda kv: kv[0])),
        "severity_totals": sev_totals,
        "files": [asdict(r) for r in records],
        "findings": [asdict(f) for f in findings],
    }


def write_reports(report: dict[str, object], out_dir: Path) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    root_name = Path(str(report.get("root", "root"))).name or "root"
    root_slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", root_name)
    json_path = out_dir / f"forensic_audit_{root_slug}_{stamp}.json"
    md_path = out_dir / f"forensic_audit_{root_slug}_{stamp}.md"
    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    findings = report.get("findings", [])
    sev = report.get("severity_totals", {})
    md_lines = [
        "# OmniForge Forensic Audit",
        "",
        f"- Generated: `{report.get('generated_at_utc')}`",
        f"- Root: `{report.get('root')}`",
        f"- Files scanned: `{report.get('file_count')}`",
        f"- Lines scanned: `{report.get('line_count')}`",
        f"- Findings: `high={sev.get('high', 0)}` `medium={sev.get('medium', 0)}` `low={sev.get('low', 0)}`",
        "",
        "## Folder Coverage",
    ]
    folder_counts: dict[str, int] = report.get("folder_file_counts", {})  # type: ignore[assignment]
    for folder, count in folder_counts.items():
        md_lines.append(f"- `{folder}`: {count} files")

    md_lines.extend(["", "## Findings (Top 250 by Severity)"])
    for item in findings[:250]:
        md_lines.append(
            f"- [{item['severity'].upper()}] `{item['rule']}` at `{item['file']}:{item['line']}` -> `{item['evidence']}`"
        )
    if len(findings) > 250:
        md_lines.append(f"- ... {len(findings) - 250} additional findings in JSON report")

    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    return json_path, md_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Run line-by-line forensic repo audit.")
    parser.add_argument(
        "--root",
        default=".",
        help="Repository root to audit",
    )
    parser.add_argument(
        "--out",
        default="artifacts/audit",
        help="Output directory for audit artifacts",
    )
    args = parser.parse_args()

    root = Path(args.root).resolve()
    out = Path(args.out).resolve()
    report = run_audit(root)
    json_path, md_path = write_reports(report, out)
    print(f"AUDIT_JSON={json_path}")
    print(f"AUDIT_MD={md_path}")
    print(
        "SUMMARY "
        f"files={report['file_count']} lines={report['line_count']} "
        f"high={report['severity_totals']['high']} "
        f"medium={report['severity_totals']['medium']} "
        f"low={report['severity_totals']['low']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
