"""Read-only planning dependent on reconciled balances and observed cash flows."""

from __future__ import annotations

import re
from decimal import ROUND_DOWN, Decimal, localcontext

from .benchmark import benchmark
from .ledger import Ledger
from .values import (
    ValidationError,
    amount,
    canonical,
    decimal_text,
    digest,
    fields,
    load_json,
    timestamp,
)


def journal_performance(ledger: Ledger, observations: list[dict], known_at: str) -> dict:
    if not isinstance(observations, list) or len(observations) < 2:
        raise ValidationError("Performance requires opening and ending valuation observations")
    known_at = timestamp(known_at)
    times = []
    for point in observations:
        fields(point, {"at", "marks"})
        times.append(timestamp(point["at"]))
    if times != sorted(set(times)) or times[-1] > known_at:
        raise ValidationError("Valuations must be unique, chronological and available by known_at")
    state = ledger.state_id()
    flows = ledger.external_flows(times[0], times[-1], known_at)
    missing = sorted(set(flows) - set(times))
    issues = [
        {"at": at, "error": "External flow has no contemporaneous valuation"} for at in missing
    ]
    points, valuations = [], []
    for at, observation in zip(times, observations):
        snapshot = ledger.snapshot(at, observation["marks"], known_at=known_at)
        valuations.append(snapshot)
        btc = [
            m
            for m in observation["marks"]
            if m["instrument_id"] == "crypto:bitcoin"
            and timestamp(m["event_time"]) == at
            and timestamp(m["available_at"]) <= known_at
        ]
        if snapshot["status"] != "complete" or not btc:
            issues.append(
                {
                    "at": at,
                    "error": "Complete NAV and a BTC mark at this exact timestamp are required",
                }
            )
            continue
        if Decimal(snapshot["nav_usd"]) <= 0:
            issues.append(
                {
                    "at": at,
                    "error": "Unitized returns require positive NAV; start a new series after recapitalization",
                }
            )
            continue
        points.append(
            {
                "at": at,
                "nav_usd": snapshot["nav_usd"],
                "btc_usd": btc[0]["price_usd"],
                "external_flow_usd": flows.get(at, "0"),
            }
        )
    if ledger.state_id() != state:
        raise ValidationError("Journal changed while building performance; rerun the report")
    result = {
        "status": "incomplete" if issues else "calculated",
        "live_enabled": False,
        "ledger_state_id": state,
        "known_at": known_at,
        "missing_flow_observations": missing,
        "issues": issues,
        "observation_sha256": digest(canonical(observations).encode()),
        "valuations": valuations,
        "performance": None,
    }
    if not issues:
        try:
            result["performance"] = benchmark(points)
        except ValidationError as exc:
            result["status"] = "incomplete"
            issues.append({"error": str(exc)})
    return result


def capital_plan(ledger: Ledger, snapshot: dict, policy: dict) -> dict:
    fields(
        policy,
        {
            "schema_version",
            "as_of",
            "planning_month",
            "reserve_usd",
            "bills_usd",
            "research_usd",
            "max_new_capital_usd",
            "expected_income_usd",
            "allocation_weights",
        },
    )
    if type(policy["schema_version"]) is not int or policy["schema_version"] != 1:
        raise ValidationError("Expected planning policy schema_version 1")
    at = timestamp(policy["as_of"])
    if at != snapshot["as_of"] or not re.fullmatch(
        r"\d{4}-(0[1-9]|1[0-2])", policy["planning_month"]
    ):
        raise ValidationError(
            "Policy must identify the snapshot timestamp and a valid planning month"
        )
    if policy["planning_month"] < at[:7]:
        raise ValidationError("A planning month cannot precede its capital snapshot")
    weights = policy["allocation_weights"]
    if not isinstance(weights, dict) or not weights:
        raise ValidationError("Explicit allocation weights are required")
    with localcontext() as ctx:
        ctx.prec = 60
        if any(
            not isinstance(k, str) or not k or amount(v) < 0 or amount(v) > 1
            for k, v in weights.items()
        ):
            raise ValidationError("Allocation weights must be decimal strings in [0,1]")
        if sum((amount(v) for v in weights.values()), Decimal(0)) != 1:
            raise ValidationError("Allocation weights must sum exactly to 1")
        needed = ("reserve_usd", "bills_usd", "research_usd", "max_new_capital_usd")
        issues = [{"error": f"Unknown policy value: {k}"} for k in needed if policy[k] is None]
        for key in (*needed, "expected_income_usd"):
            if policy[key] is not None and amount(policy[key]) < 0:
                raise ValidationError("Planning amounts must be nonnegative or null")
        if snapshot["status"] != "complete":
            issues.append({"error": "Account coverage and valuation must be complete"})
        if ledger.state_id() != snapshot["ledger_state_id"]:
            raise ValidationError("Snapshot is no longer current for this journal")
        reports = []
        with ledger.connection() as conn:
            for raw, sha in conn.execute(
                "SELECT report,source_sha256 FROM reconciliations ORDER BY bundle_sha256"
            ):
                report = load_json(raw.encode())
                if report["period_end"] == at and report["available_at"] <= snapshot["known_at"]:
                    reports.append((report, sha))
        selected = {}
        for report, sha in sorted(
            reports, key=lambda r: (r[0]["available_at"], r[0]["bundle_sha256"])
        ):
            for account in report["accounts"]:
                key = account["account_id"]
                if (
                    key in selected
                    and selected[key][0] == report["available_at"]
                    and selected[key][1] != account
                ):
                    issues.append(
                        {
                            "account_id": key,
                            "error": "Conflicting cash assertions at the same availability time",
                        }
                    )
                selected[key] = (report["available_at"], account, sha)
        cash_rows, available_cash = [], Decimal(0)
        for account in snapshot["coverage"]:
            if account == "bedrock:transit":
                if any(
                    p["account_id"] == account and amount(p["quantity"])
                    for p in snapshot["positions"]
                ):
                    issues.append({"error": "An in-transit balance remains unresolved"})
                continue
            chosen = selected.get(account)
            if chosen is None:
                issues.append(
                    {
                        "account_id": account,
                        "error": "No reconciled settlement evidence at this timestamp",
                    }
                )
                continue
            _, detail, sha = chosen
            book = {
                p["instrument_id"]: amount(p["quantity"])
                for p in snapshot["positions"]
                if p["account_id"] == account
            }
            expected = {i: amount(q) for i, q in detail["closing"].items() if amount(q)}
            if book != expected:
                issues.append(
                    {
                        "account_id": account,
                        "error": "Journal has changed since closing-balance reconciliation",
                    }
                )
            settled, holds = detail["settled_cash_usd"], detail["cash_holds_usd"]
            free = None
            if settled is None or holds is None:
                issues.append(
                    {"account_id": account, "error": "Settled cash or total holds are unknown"}
                )
            else:
                free = max(
                    Decimal(0),
                    min(amount(settled), max(book.get("cash:USD", Decimal(0)), Decimal(0)))
                    - amount(holds),
                )
                available_cash += free
            cash_rows.append(
                {
                    "account_id": account,
                    "provider_scope": detail["provider_scope"],
                    "settled_cash_usd": settled,
                    "cash_holds_usd": holds,
                    "free_cash_usd": decimal_text(free) if free is not None else None,
                    "source_sha256": sha,
                }
            )
        if ledger.state_id() != snapshot["ledger_state_id"]:
            raise ValidationError("Journal changed while building the capital plan")
        result = {
            "status": "blocked" if issues else "calculated",
            "live_enabled": False,
            "transfers_authorized": False,
            "orders_authorized": False,
            "as_of": at,
            "planning_month": policy["planning_month"],
            "ledger_state_id": snapshot["ledger_state_id"],
            "policy_sha256": digest(canonical(policy).encode()),
            "issues": issues,
            "account_cash": cash_rows,
            "expected_income_usd": policy["expected_income_usd"],
            "expected_income_included_in_funding": False,
            "free_settled_cash_usd": None,
            "reserve_usd": policy["reserve_usd"],
            "bills_usd": policy["bills_usd"],
            "research_usd": policy["research_usd"],
            "capital_proposal_usd": None,
            "shortfall_usd": None,
            "allocation_proposal": None,
            "unallocated_rounding_cash_usd": None,
        }
        if not issues:
            obligations = sum(
                (amount(policy[k]) for k in ("reserve_usd", "bills_usd", "research_usd")),
                Decimal(0),
            )
            proposal = min(
                max(Decimal(0), available_cash - obligations), amount(policy["max_new_capital_usd"])
            )
            proposal = proposal.quantize(Decimal("0.01"), rounding=ROUND_DOWN)
            allocation = {
                name: (proposal * amount(weight)).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
                for name, weight in sorted(weights.items())
            }
            result.update(
                free_settled_cash_usd=decimal_text(available_cash),
                capital_proposal_usd=decimal_text(proposal),
                shortfall_usd=decimal_text(max(Decimal(0), obligations - available_cash)),
                allocation_proposal={name: decimal_text(qty) for name, qty in allocation.items()},
                unallocated_rounding_cash_usd=decimal_text(
                    proposal - sum(allocation.values(), Decimal(0))
                ),
            )
        result["plan_id"] = digest(canonical(result).encode())
        return result


def phase_one_report(ledger: Ledger, observations: list[dict], policy: dict, known_at: str) -> dict:
    before = ledger.state_id()
    performance = journal_performance(ledger, observations, known_at)
    snapshot = performance["valuations"][-1]
    plan = capital_plan(ledger, snapshot, policy)
    if before != ledger.state_id():
        raise ValidationError("Journal changed during the reporting cycle; rerun")
    report = {
        "schema_version": 1,
        "stage": "phase_one",
        "mode": "read_only",
        "data_modes": snapshot["data_modes"],
        "live_enabled": False,
        "as_of": snapshot["as_of"],
        "known_at": snapshot["known_at"],
        "ledger_state_id": before,
        "snapshot": snapshot,
        "performance": performance,
        "capital_plan": plan,
        "status": "complete"
        if performance["status"] == "calculated" and plan["status"] == "calculated"
        else "incomplete",
    }
    report["report_id"] = digest(canonical(report).encode())
    return report
