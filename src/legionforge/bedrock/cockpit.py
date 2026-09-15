"""A portable, offline HTML view of a read-only phase-one report."""

from decimal import Decimal, localcontext
from html import escape


def render_report(report: dict) -> str:
    def number(value, places=2, percent=False):
        if value is None:
            return None
        with localcontext() as ctx:
            ctx.prec = 80
            numeric = Decimal(value) * (100 if percent else 1)
            return f"{numeric:,.{places}f}" + ("%" if percent else "")

    def text(value):
        return escape("Unavailable" if value is None else str(value), quote=True)

    def table(headers, rows):
        return (
            "<div class='table-wrap'><table><thead><tr>"
            + "".join(f"<th>{text(h)}</th>" for h in headers)
            + "</tr></thead><tbody>"
            + "".join(
                "<tr>" + "".join(f"<td>{text(v)}</td>" for v in row) + "</tr>" for row in rows
            )
            + "</tbody></table></div>"
        )

    snapshot, plan = report["snapshot"], report["capital_plan"]
    performance = report["performance"]["performance"]
    last = performance["points"][-1] if performance else {}
    fixture = "contract_fixture" in report["data_modes"]
    label = "SYNTHETIC TEST FIXTURE" if fixture else "IMPORTED STATEMENTS · READ ONLY"
    cards = [
        ("USD net asset value", number(snapshot["nav_usd"])),
        ("BTC net asset value", number(snapshot["nav_btc"], places=8)),
        ("Free settled cash · USD", number(plan["free_settled_cash_usd"])),
        ("Capital proposal · USD", number(plan["capital_proposal_usd"])),
    ]
    positions = table(
        ["Account", "Instrument", "Quantity", "Value · USD"],
        [
            (p["account_id"], p["instrument_id"], p["quantity"], number(p["value_usd"]))
            for p in snapshot["positions"]
        ],
    )
    coverage = table(
        ["Account", "Coverage", "Source hash"],
        [(a, d["status"], d["source_sha256"]) for a, d in snapshot["coverage"].items()],
    )
    cash = table(
        ["Account", "Scope", "Settled cash", "Holds", "Free cash"],
        [
            (
                a["account_id"],
                a["provider_scope"],
                number(a["settled_cash_usd"]),
                number(a["cash_holds_usd"]),
                number(a["free_cash_usd"]),
            )
            for a in plan["account_cash"]
        ],
    )
    allocations = table(
        ["Proposed sleeve", "USD"],
        [(s, number(v)) for s, v in (plan["allocation_proposal"] or {}).items()],
    )
    issues = report["performance"]["issues"] + plan["issues"]
    issues_html = "".join(
        f"<li>{text(i.get('account_id', i.get('at', '')))} {text(i['error'])}</li>" for i in issues
    )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>BEDROCK · Phase one</title>
<style>
:root{{color-scheme:light;--ink:#182735;--muted:#516475;--line:#cbd4db;--accent:#1c5773}}
*{{box-sizing:border-box}}body{{margin:0;background:#f5f3ed;color:var(--ink);font:16px/1.6 system-ui,sans-serif}}
main{{max-width:1150px;margin:auto;padding:30px 22px 60px}}header{{border-bottom:3px solid var(--ink);padding-bottom:24px}}
h1{{font:52px/1.1 Georgia,serif;margin:16px 0}}h2{{font:28px Georgia,serif;margin-top:35px}}p{{max-width:85ch}}
.label{{font-size:12px;letter-spacing:.12em;font-weight:800;color:var(--accent)}}.muted{{color:var(--muted)}}
.cards{{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin:28px 0}}
.card{{background:#fff;padding:18px;border:1px solid var(--line);min-width:0}}.card b{{display:block;font-size:23px;overflow-wrap:anywhere}}
.card span{{font-size:13px;color:var(--muted)}}table{{border-collapse:collapse;width:100%;background:#fff;font-size:14px}}
.table-wrap{{overflow:auto}}th,td{{padding:12px;text-align:left;border-bottom:1px solid var(--line);vertical-align:top}}
td{{overflow-wrap:anywhere}}th{{color:var(--accent)}}.notice{{border-left:4px solid var(--accent);padding:12px 18px;background:#e7eef1}}
code{{overflow-wrap:anywhere;font-size:12px}}footer{{margin-top:35px;border-top:1px solid var(--line);padding-top:15px}}
@media(max-width:750px){{.cards{{grid-template-columns:repeat(2,1fr)}}h1{{font-size:40px}}}}
</style></head><body><main>
<header><div class="label">{label}</div><h1>BEDROCK</h1><p>Phase one · Account truth and capital planning</p>
<p class="muted">Valued at {text(report["as_of"])}<br>Information cutoff {text(report["known_at"])}</p>
<div class="notice">Report: {text(report["status"])}. This report cannot place orders or transfer funds.
{"All displayed figures are synthetic test inputs." if fixture else "Coverage applies to declared accounts; source authenticity and completeness require verification."}</div></header>
<div class="cards">{"".join(f'<div class="card"><span>{text(k)}</span><b>{text(v)}</b></div>' for k, v in cards)}</div>
<section><h2>Items needing resolution</h2>{"<ul>" + issues_html + "</ul>" if issues else "<p>No unresolved calculation checks in this report.</p>"}</section>
<section><h2>Holdings and coverage</h2>{positions}<p>Coverage is based on imported evidence and reconciliation.</p>{coverage}</section>
<section><h2>Cash-flow-neutral performance</h2>
{table(["Metric", "Value"], [("USD time-weighted return", number(last.get("usd_time_weighted_return"), percent=True)), ("BTC-relative return", number(last.get("btc_relative_return"), percent=True)), ("Same-flow BTC shadow · USD", number(last.get("btc_shadow_nav_usd")))])}
<p class="muted">Requires a NAV and BTC observation at every external cash-flow timestamp. The BTC shadow is frictionless.</p></section>
<section><h2>Capital waterfall</h2>{cash}
{table(["Commitment", "USD"], [(label, number(value)) for label, value in [("Protected reserve", plan["reserve_usd"]), ("Committed bills", plan["bills_usd"]), ("Research budget", plan["research_usd"]), ("Funding shortfall", plan["shortfall_usd"]), ("Expected income — excluded from funding", plan["expected_income_usd"])]])}
<h2>Allocation proposal</h2>{allocations}<p>Rounding cash retained: {text(number(plan["unallocated_rounding_cash_usd"]))} USD. Proposals do not authorize execution.</p></section>
<footer><p>Report ID <code>{text(report["report_id"])}</code><br>Journal state <code>{text(report["ledger_state_id"])}</code><br>
Policy hash <code>{text(plan["policy_sha256"])}</code></p><p class="muted">Offline report · No external scripts, tracking or account connections.</p></footer>
</main></body></html>"""
