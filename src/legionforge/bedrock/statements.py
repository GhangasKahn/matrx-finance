"""Reconcile explicit BEDROCK activity packages before changing the journal.

The CSV dialect is our interchange contract, not an inferred Coinbase export.
Native provider mappings require an actual export or an authoritative schema.
"""

from __future__ import annotations

import csv
import io
from collections import defaultdict
from decimal import Decimal, localcontext
from pathlib import Path

from .ledger import Ledger, ReconciliationEvidence, book_balances
from .values import (
    ValidationError,
    amount,
    canonical,
    decimal_text,
    digest,
    fields,
    identifier,
    load_json,
    timestamp,
)

COLUMNS = (
    "transaction_id",
    "account_id",
    "event_time",
    "available_at",
    "status",
    "kind",
    "symbol",
    "quantity",
    "cash_delta_usd",
    "fee_usd",
    "transfer_id",
    "reverses_id",
)
OUTSIDE = "bedrock:outside"
TRANSIT = "bedrock:transit"


def event_id(account: str, external_id: str) -> str:
    return "csv:" + digest(canonical([account, external_id]).encode())


def balances(value: dict) -> dict[str, str]:
    if not isinstance(value, dict) or "cash:USD" not in value:
        raise ValidationError("Every balance map must explicitly include cash:USD, even when zero")
    return {identifier(key): decimal_text(amount(qty)) for key, qty in value.items()}


def resolve_symbol(symbol: str, at: str, instruments: list[dict]) -> str:
    matches = [
        x["instrument_id"]
        for x in instruments
        if x["symbol"] == symbol
        and x["valid_from"] <= at
        and (x["valid_to"] is None or at < x["valid_to"])
    ]
    if len(matches) != 1:
        raise ValidationError(f"Unresolved or ambiguous instrument: {symbol} at {at}")
    return matches[0]


def read_package(directory: Path) -> tuple[dict, dict[str, bytes], str]:
    manifest_raw = (directory / "manifest.json").read_bytes()
    manifest = load_json(manifest_raw)
    fields(
        manifest,
        {
            "schema_version",
            "format",
            "data_mode",
            "source_ref",
            "period_start",
            "period_end",
            "available_at",
            "coverage",
            "accounts",
            "instruments",
            "files",
        },
    )
    if type(manifest["schema_version"]) is not int or manifest["schema_version"] != 1:
        raise ValidationError("Expected package schema_version 1")
    if manifest["format"] != "bedrock_activity_csv_v1":
        raise ValidationError("Unsupported format; native provider CSV must be mapped explicitly")
    if manifest["data_mode"] not in ("statement", "contract_fixture"):
        raise ValidationError("Invalid package data_mode")
    if manifest["coverage"] not in ("complete", "partial", "unknown"):
        raise ValidationError("Invalid package coverage")
    if not isinstance(manifest["source_ref"], str) or not manifest["source_ref"].strip():
        raise ValidationError("source_ref is required")
    start, end, available = (
        timestamp(manifest[k]) for k in ("period_start", "period_end", "available_at")
    )
    if not start < end <= available:
        raise ValidationError("Require period_start < period_end <= available_at")
    manifest.update(period_start=start, period_end=end, available_at=available)
    if not isinstance(manifest["files"], list) or not manifest["files"]:
        raise ValidationError("An explicit file inventory is required")
    files = {"manifest.json": manifest_raw}
    for item in manifest["files"]:
        fields(item, {"name", "sha256", "rows"})
        name = item["name"]
        if not isinstance(name, str) or Path(name).name != name or not name.endswith(".csv"):
            raise ValidationError("Activity filenames must be local CSV basenames")
        if name in files or type(item["rows"]) is not int or item["rows"] < 0:
            raise ValidationError("Duplicate filename or invalid row count")
        path = directory / name
        if path.is_symlink():
            raise ValidationError("Activity files cannot be symbolic links")
        data = path.read_bytes()
        if len(data) > 20_000_000 or digest(data) != item["sha256"]:
            raise ValidationError(f"Source hash/size check failed: {name}")
        files[name] = data
    if {p.name for p in directory.glob("*.csv")} != set(files) - {"manifest.json"}:
        raise ValidationError("CSV file inventory differs from manifest")
    bundle = digest(
        canonical({name: digest(data) for name, data in sorted(files.items())}).encode()
    )
    return manifest, files, bundle


def reconcile_package(
    directory: Path, ledger: Ledger | None = None, *, commit: bool = False
) -> dict:
    if commit and ledger is None:
        raise ValidationError("Import requires a journal")
    manifest, files, bundle = read_package(directory)
    if ledger is not None:
        with ledger.connection() as conn:
            receipt = conn.execute(
                "SELECT report FROM reconciliations WHERE bundle_sha256=?", (bundle,)
            ).fetchone()
            if receipt:
                result = load_json(receipt[0].encode())
                result["import_status"] = "already_imported"
                return result
    with localcontext() as ctx:
        ctx.prec = 60
        return _reconcile(manifest, files, bundle, ledger, commit)


def _reconcile(manifest, files, bundle, ledger, commit):
    start, end, available = (manifest[k] for k in ("period_start", "period_end", "available_at"))
    if not isinstance(manifest["accounts"], list) or not manifest["accounts"]:
        raise ValidationError("Declare every account covered by this package")
    accounts = {}
    for account in manifest["accounts"]:
        fields(
            account,
            {
                "account_id",
                "provider_scope",
                "opening",
                "closing",
                "settled_cash_usd",
                "cash_holds_usd",
            },
        )
        key = identifier(account["account_id"])
        if key in accounts or key.startswith("bedrock:"):
            raise ValidationError("Duplicate or reserved account ID")
        if not isinstance(account["provider_scope"], str) or not account["provider_scope"].strip():
            raise ValidationError("provider_scope must explicitly identify the covered service")
        account["opening"], account["closing"] = (
            balances(account["opening"]),
            balances(account["closing"]),
        )
        for field in ("settled_cash_usd", "cash_holds_usd"):
            if account[field] is not None and amount(account[field]) < 0:
                raise ValidationError(f"{field} must be nonnegative or null")
        accounts[key] = account
    instruments = manifest["instruments"]
    if not isinstance(instruments, list):
        raise ValidationError("instruments must be an array")
    for instrument in instruments:
        fields(instrument, {"symbol", "instrument_id", "valid_from", "valid_to", "source_ref"})
        identifier(instrument["instrument_id"])
        if instrument["instrument_id"] == "cash:USD":
            raise ValidationError("USD cash uses cash_delta_usd, not a symbol mapping")
        if not instrument["symbol"] or not instrument["source_ref"]:
            raise ValidationError("Instrument symbol and identity source are required")
        instrument["valid_from"] = timestamp(instrument["valid_from"])
        if instrument["valid_to"] is not None:
            instrument["valid_to"] = timestamp(instrument["valid_to"])
            if instrument["valid_to"] <= instrument["valid_from"]:
                raise ValidationError("Invalid date-effective identity interval")
    known_instruments = {x["instrument_id"] for x in instruments} | {"cash:USD"}
    for account in accounts.values():
        if (set(account["opening"]) | set(account["closing"])) - known_instruments:
            raise ValidationError("Opening/closing position has no instrument identity evidence")
    issues, rows, seen, duplicate_rows = [], [], {}, 0
    source_row_count = 0
    for item in manifest["files"]:
        reader = csv.DictReader(io.StringIO(files[item["name"]].decode("utf-8-sig")), strict=True)
        if (
            reader.fieldnames is None
            or len(reader.fieldnames) != len(COLUMNS)
            or set(reader.fieldnames) != set(COLUMNS)
        ):
            raise ValidationError(f"Expected BEDROCK CSV columns: {item['name']}")
        count = 0
        for raw_row in reader:
            count += 1
            location = {"file": item["name"], "line": reader.line_num}
            try:
                if set(raw_row) != set(COLUMNS) or any(v is None for v in raw_row.values()):
                    raise ValidationError("Malformed CSV row")
                row = dict(raw_row)
                tx = row["transaction_id"]
                if not tx or len(tx) > 256:
                    raise ValidationError("A stable external transaction ID is required")
                key = (row["account_id"], tx)
                if key in seen:
                    if seen[key] != row:
                        raise ValidationError(
                            "Conflicting transaction ID; preserve the original and supply a reversal"
                        )
                    duplicate_rows += 1
                    continue
                seen[key] = row.copy()
                if row["account_id"] not in accounts:
                    raise ValidationError("Transaction account is outside the package scope")
                row["event_time"], row["available_at"] = (
                    timestamp(row["event_time"]),
                    timestamp(row["available_at"]),
                )
                if (
                    not start < row["event_time"] <= end
                    or not row["event_time"] <= row["available_at"] <= available
                ):
                    raise ValidationError(
                        "Transaction falls outside the declared event/availability period"
                    )
                if row["status"] not in ("settled", "pending"):
                    raise ValidationError("Unknown settlement status")
                if row["kind"] not in (
                    "deposit",
                    "withdrawal",
                    "trade",
                    "transfer",
                    "fee",
                    "dividend",
                    "split",
                    "correction",
                ):
                    raise ValidationError(f"Unsupported transaction kind: {row['kind']}")
                qty, cash, fee = (amount(row[k]) for k in ("quantity", "cash_delta_usd", "fee_usd"))
                if not qty and not cash:
                    raise ValidationError("A transaction must change cash or quantity")
                if fee < 0 and row["kind"] != "correction":
                    raise ValidationError("A negative fee requires an explicit correction")
                row["instrument_id"] = (
                    resolve_symbol(row["symbol"], row["event_time"], instruments) if qty else None
                )
                if not qty and row["symbol"]:
                    raise ValidationError("Cash-only rows must leave symbol empty")
                if row["kind"] != "transfer" and row["transfer_id"]:
                    raise ValidationError("transfer_id is only valid on transfer rows")
                if row["kind"] != "correction" and row["reverses_id"]:
                    raise ValidationError("reverses_id is only valid on correction rows")
                kind = row["kind"]
                if kind in ("deposit", "withdrawal", "dividend", "fee") and qty:
                    raise ValidationError("This cash-only kind cannot change security quantities")
                if kind in ("deposit", "dividend") and cash <= 0:
                    raise ValidationError("Deposit/dividend cash must be positive")
                if kind in ("withdrawal", "fee") and cash >= 0:
                    raise ValidationError("Withdrawal/fee cash must be negative")
                if kind == "trade" and (not qty or qty * cash >= 0):
                    raise ValidationError("A trade needs opposite security and net-cash directions")
                if kind == "split" and (not qty or cash or fee):
                    raise ValidationError(
                        "Split requires an explicit quantity delta and zero cash/fee"
                    )
                if kind in ("deposit", "withdrawal", "dividend", "transfer") and fee:
                    raise ValidationError("For this kind, report fees as separate fee rows")
                if kind == "fee" and fee != -cash:
                    raise ValidationError("Fee row must report the same fee and cash debit")
                if kind == "transfer" and (not row["transfer_id"] or (bool(qty) == bool(cash))):
                    raise ValidationError(
                        "Transfer requires an ID and exactly one transferred instrument"
                    )
                if kind == "correction" and not row["reverses_id"]:
                    raise ValidationError("Correction requires the external ID it reverses")
                row["location"] = location
                rows.append(row)
            except ValidationError as exc:
                issues.append({**location, "error": str(exc)})
        source_row_count += count
        if count != item["rows"]:
            issues.append({"file": item["name"], "error": "Row count differs from manifest"})
    if manifest["coverage"] != "complete":
        issues.append({"error": "Partial/unknown acquisition cannot create complete book coverage"})
    settled = [r for r in rows if r["status"] == "settled"]
    pending = [r for r in rows if r["status"] == "pending"]
    expected = {
        a: defaultdict(Decimal, {i: amount(q) for i, q in x["opening"].items()})
        for a, x in accounts.items()
    }
    events, event_map, transfers = [], {}, defaultdict(list)
    existing_accounts, existing_reversals = set(), set()
    if ledger is not None:
        with ledger.connection() as conn:
            existing_accounts = {r[0] for r in conn.execute("SELECT account_id FROM accounts")}
            existing_reversals = {
                r[0] for r in conn.execute("SELECT original_event_id FROM event_reversals")
            }
            for row in pending:
                if conn.execute(
                    "SELECT 1 FROM events WHERE event_id=?",
                    (event_id(row["account_id"], row["transaction_id"]),),
                ).fetchone():
                    issues.append(
                        {
                            **row["location"],
                            "error": "A settled journal event cannot regress to pending",
                        }
                    )
            for row in settled:
                if row["reverses_id"]:
                    target = event_id(row["account_id"], row["reverses_id"])
                    found = conn.execute(
                        "SELECT kind,event_time,available_at FROM events WHERE event_id=?",
                        (target,),
                    ).fetchone()
                    if found:
                        event_map[target] = {
                            "kind": found[0],
                            "event_time": found[1],
                            "available_at": found[2],
                            "postings": [
                                {"account_id": a, "instrument_id": i, "quantity": q}
                                for a, i, q in conn.execute(
                                    "SELECT account_id,instrument_id,quantity FROM postings WHERE event_id=? ORDER BY ordinal",
                                    (target,),
                                )
                            ],
                        }
    for row in settled:
        account = row["account_id"]
        qty, cash = amount(row["quantity"]), amount(row["cash_delta_usd"])
        expected[account]["cash:USD"] += cash
        if qty:
            expected[account][row["instrument_id"]] += qty
        if row["kind"] == "transfer":
            transfers[row["transfer_id"]].append(row)
            continue
        record = make_event(row, OUTSIDE)
        events.append(record)
        event_map[record["event_id"]] = record
    reversed_ids, reversal_links = set(), {}
    correction_ids = {
        event_id(r["account_id"], r["transaction_id"]) for r in settled if r["kind"] == "correction"
    }
    for row in settled:
        if row["kind"] != "correction":
            continue
        record = event_map[event_id(row["account_id"], row["transaction_id"])]
        target_id = event_id(row["account_id"], row["reverses_id"])
        target = event_map.get(target_id)
        if (
            target is None
            or target is record
            or target_id in reversed_ids
            or target_id in existing_reversals
            or target_id in correction_ids
            or target["kind"] in ("transfer", "opening", "correction")
            or target["event_time"] > record["event_time"]
            or target["available_at"] > record["available_at"]
            or posting_map(record) != {k: -v for k, v in posting_map(target).items()}
        ):
            issues.append(
                {
                    **row["location"],
                    "error": "Correction must exactly reverse one eligible, earlier event",
                }
            )
        else:
            record["kind"] = {"deposit": "withdrawal", "withdrawal": "deposit"}.get(
                target["kind"], "correction"
            )
            reversed_ids.add(target_id)
            reversal_links[target_id] = record["event_id"]
    for transfer_id, pair in transfers.items():
        vector = lambda r: (
            r["instrument_id"] or "cash:USD",
            amount(r["quantity"]) if r["instrument_id"] else amount(r["cash_delta_usd"]),
        )
        if (
            len(pair) != 2
            or pair[0]["account_id"] == pair[1]["account_id"]
            or vector(pair[0])[0] != vector(pair[1])[0]
            or vector(pair[0])[1] != -vector(pair[1])[1]
        ):
            issues.append(
                {
                    "transfer_id": transfer_id,
                    "error": "Internal transfer requires two equal, opposite account legs",
                }
            )
            continue
        outgoing = next(r for r in pair if vector(r)[1] < 0)
        incoming = next(r for r in pair if vector(r)[1] > 0)
        if outgoing["event_time"] > incoming["event_time"]:
            issues.append({"transfer_id": transfer_id, "error": "Receipt predates sending leg"})
            continue
        events.extend(make_event(r, TRANSIT) for r in pair)
    pending_debits = defaultdict(Decimal)
    for row in pending:
        pending_debits[row["account_id"]] += max(Decimal(0), -amount(row["cash_delta_usd"]))
    differences, account_reports = [], []
    for key, account in accounts.items():
        closing = {i: amount(q) for i, q in account["closing"].items()}
        for instrument in sorted(set(expected[key]) | set(closing)):
            difference = expected[key].get(instrument, Decimal(0)) - closing.get(
                instrument, Decimal(0)
            )
            differences.append(
                {
                    "account_id": key,
                    "instrument_id": instrument,
                    "computed": decimal_text(expected[key].get(instrument, Decimal(0))),
                    "reported": decimal_text(closing.get(instrument, Decimal(0))),
                    "difference": decimal_text(difference),
                }
            )
            if difference:
                issues.append(
                    {
                        "account_id": key,
                        "instrument_id": instrument,
                        "error": "Closing balance does not reconcile",
                    }
                )
        cash = max(closing["cash:USD"], Decimal(0))
        settled_cash, holds = account["settled_cash_usd"], account["cash_holds_usd"]
        if settled_cash is not None and amount(settled_cash) > cash:
            issues.append(
                {"account_id": key, "error": "Settled cash exceeds positive closing cash"}
            )
        if holds is not None and amount(holds) < pending_debits[key]:
            issues.append({"account_id": key, "error": "Cash holds omit known pending debits"})
        account_reports.append({**account, "pending_debits_usd": decimal_text(pending_debits[key])})
    opening = {a: x["opening"] for a, x in accounts.items()}
    closing = {a: x["closing"] for a, x in accounts.items()}
    if transfers or TRANSIT in existing_accounts:
        opening[TRANSIT] = {"cash:USD": "0"}
        closing[TRANSIT] = {"cash:USD": "0"}
    seeds = frozenset(a for a in opening if a not in existing_accounts)
    if ledger is not None:
        with ledger.connection() as conn:
            for account, opening_balances in opening.items():
                if account in existing_accounts:
                    actual = book_balances(conn, account, start, available)
                    want = {i: amount(q) for i, q in opening_balances.items() if amount(q)}
                    if actual != want:
                        issues.append(
                            {
                                "account_id": account,
                                "error": "Opening statement differs from existing journal",
                            }
                        )
    report = {
        "schema_version": 1,
        "stage": "phase_one",
        "status": "blocked" if issues else "reconciled",
        "data_mode": manifest["data_mode"],
        "live_enabled": False,
        "bundle_sha256": bundle,
        "source_ref": manifest["source_ref"],
        "source_sha256": {n: digest(d) for n, d in sorted(files.items())},
        "period_start": start,
        "period_end": end,
        "available_at": available,
        "source_rows": source_row_count,
        "duplicate_rows": duplicate_rows,
        "settled_rows": len(settled),
        "pending_rows": len(pending),
        "issues": issues,
        "differences": differences,
        "accounts": account_reports,
        "pending": [{k: v for k, v in r.items() if k != "location"} for r in pending],
        "reversal_links": reversal_links,
        "external_transaction_ids": [
            {"account_id": r["account_id"], "transaction_id": r["transaction_id"]} for r in rows
        ],
        "coverage_scope": "declared accounts only; source authenticity and inventory completeness are unverified",
        "availability_evidence": "importer-supplied timestamps; not an independently captured historical feed",
        "import_status": "not_imported",
    }
    if issues or not commit:
        return report
    for account in sorted(seeds):
        postings = []
        for instrument, qty in opening[account].items():
            if amount(qty):
                postings.extend(make_postings(account, OUTSIDE, instrument, amount(qty)))
        if postings:
            events.append(
                {
                    "event_id": "opening:" + digest(canonical([account, start]).encode()),
                    "event_time": start,
                    "available_at": available,
                    "kind": "opening",
                    "postings": postings,
                }
            )
    normalized = {
        "schema_version": 1,
        "data_mode": manifest["data_mode"],
        "source_ref": "bedrock-package:" + bundle,
        "accounts": [{"account_id": a, "in_scope": True} for a in sorted(opening)]
        + [{"account_id": OUTSIDE, "in_scope": False}],
        "coverage": [],
        "events": sorted(events, key=lambda e: (e["event_time"], e["event_id"])),
    }
    evidence = ReconciliationEvidence(
        bundle, files, start, end, available, opening, closing, seeds, report
    )
    result = ledger.import_bytes(canonical(normalized).encode(), evidence=evidence)
    report["import_status"] = result["status"]
    report["journal_source_sha256"] = result["source_sha256"]
    return report


def make_postings(account, counterparty, instrument, quantity):
    return [
        {"account_id": account, "instrument_id": instrument, "quantity": decimal_text(quantity)},
        {
            "account_id": counterparty,
            "instrument_id": instrument,
            "quantity": decimal_text(-quantity),
        },
    ]


def make_event(row, counterparty):
    postings = []
    if amount(row["quantity"]):
        postings.extend(
            make_postings(
                row["account_id"], counterparty, row["instrument_id"], amount(row["quantity"])
            )
        )
    if amount(row["cash_delta_usd"]):
        postings.extend(
            make_postings(
                row["account_id"], counterparty, "cash:USD", amount(row["cash_delta_usd"])
            )
        )
    return {
        "event_id": event_id(row["account_id"], row["transaction_id"]),
        "event_time": row["event_time"],
        "available_at": row["available_at"],
        "kind": row["kind"],
        "postings": postings,
    }


def posting_map(event):
    result = defaultdict(Decimal)
    for p in event["postings"]:
        result[(p["account_id"], p["instrument_id"])] += amount(p["quantity"])
    return dict(result)
