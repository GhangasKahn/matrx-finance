# Phase one: account truth and capital planning

This build provides statement-package reconciliation, a journal-to-return-series
bridge, a monthly capital proposal and an offline HTML report. It runs locally
with Python 3.12+ and the standard library. The committed example is synthetic.
Native Coinbase exports and actual account balances have not been mapped or
verified. This is a tested development increment, not a completed production
investment system.

The branch is `codex/bedrock-phase-one`, based on `codex/bedrock-foundation` and
dependent on foundation PR #13. See [validation evidence](PHASE_ONE_VALIDATION.md)
and [the next bounded task](NEXT_TASK.md).

## Run the complete example

```bash
python3 scripts/check_bedrock.py
python3 scripts/phase_one_example.py
```

The example writes a journal, reconciliation receipt, full-precision JSON report
and offline `report.html` under `artifacts/bedrock/phase-one-example/`. Open the
HTML file in a browser. Re-running the example does not duplicate journal events.
The Cursor workspace includes a task for this command.

The equivalent individual steps are:

```bash
python3 bin/bedrock check-package --package examples/bedrock/phase-one/package
python3 bin/bedrock import-package --package examples/bedrock/phase-one/package --db artifacts/bedrock/phase-one-example/journal.db
python3 bin/bedrock phase-one-report --db artifacts/bedrock/phase-one-example/journal.db --observations examples/bedrock/phase-one/observations.fixture.json --policy examples/bedrock/phase-one/policy.fixture.json --known-at 2024-02-01T00:00:00Z --html artifacts/bedrock/phase-one-example/report.html
```

`check-package` optionally accepts `--db` to compare opening balances with an
existing journal. It never imports activity. `import-package` repeats the checks
inside the database write transaction. JSON is printed to standard output.
Blocked/incomplete results and invalid input return exit code 2.

Keep real statements, observations and policies under ignored `artifacts/`, in a
separate database using `data_mode: "statement"`. Fixture and statement data cannot
share a database. Do not commit real account data or credentials.

## Explicit statement contract

`bedrock_activity_csv_v1` is BEDROCK's interchange format. It is **not a native
Coinbase CSV parser**. A provider adapter must map source columns, status meanings,
cash timing and account scope using evidence from that provider. Preserve the
original native export alongside the mapped package.

A package contains `manifest.json` and the listed UTF-8 CSV files. The checked-in
[manifest](../../examples/bedrock/phase-one/package/manifest.json) and
[activity file](../../examples/bedrock/phase-one/package/activity.csv) are complete
machine-readable examples. Required manifest fields:

| Field | Meaning |
| --- | --- |
| `schema_version`, `format` | Integer `1`, string `bedrock_activity_csv_v1` |
| `data_mode`, `source_ref` | `statement` or `contract_fixture`; source provenance |
| `period_start`, `period_end` | Opening and closing instants; opening precedes closing |
| `available_at` | Availability of complete package evidence; no earlier than closing |
| `coverage` | `complete`, `partial` or `unknown`; only complete packages can import |
| `files` | Every CSV basename, raw SHA-256 and parsed data-row count |
| `accounts` | Account IDs, provider scope, opening/closing quantities, settled USD cash and total USD holds |
| `instruments` | Symbol, stable instrument ID, `valid_from`, `valid_to` and identity `source_ref` |

Each account has exactly `account_id`, `provider_scope`, `opening`, `closing`,
`settled_cash_usd` and `cash_holds_usd`. Balance maps use stable instrument IDs and
explicitly contain `cash:USD`, including when zero. Card liabilities remain
negative. Settlement and holds may be `null` when unknown; this blocks capital
planning even if book quantities reconcile. Scope must distinguish, for example,
a crypto service from a separate securities account.

Symbol mappings apply on `[valid_from, valid_to)`, with `null` meaning no end.
Every quantity-changing row must resolve to exactly one mapping at its event time.
Opening/closing instruments must have an identity entry. The importer supplies
this evidence; the implementation does not independently verify issuer identity,
historical symbol changes or the provider's account inventory.

CSV columns, in any order, are exactly:

```text
transaction_id,account_id,event_time,available_at,status,kind,symbol,quantity,cash_delta_usd,fee_usd,transfer_id,reverses_id
```

Money and quantity inputs are plain decimal strings, never JSON numbers. Rows
belong to `(period_start, period_end]`: activity at the opening instant is already
in the opening balance. Require `event_time <= available_at <=` package availability.
All timestamps are UTC. A native adapter must document whether its event time is
posting or settlement time; order-creation time cannot silently substitute for it.

`cash_delta_usd` is signed **net cash including fees**. A purchase of $200 with a
$2 fee uses net cash `-202` and fee `2` in the synthetic example. The fee remains
metadata in the raw source; it is not debited twice. Cash-only rows have quantity
`0` and an empty symbol.

| Kind | Supported economic effect |
| --- | --- |
| `deposit`, `withdrawal` | Positive/negative external USD flow; fees use a separate row |
| `trade` | One instrument against oppositely signed net USD cash |
| `transfer` | One instrument between two declared accounts with a shared transfer ID |
| `fee` | Negative cash and an equal positive fee amount |
| `dividend` | Positive cash income, excluded from external contributions |
| `split` | Explicit quantity adjustment, zero cash and fee |
| `correction` | Exact inverse of an earlier eligible transaction identified by `reverses_id` |

Pending rows remain in the receipt and raw files, outside posted activity. Total
cash holds cannot be less than known pending cash debits. Pending income is not
spendable cash. A pending transaction can settle in a later package using the same
external ID and its actual posting time. Posted events cannot regress to pending.
Cancellations and more complex provider state histories need an explicit native
mapping; unsupported statuses fail.

Internal transfers require exactly two equal, opposite legs for the same
instrument and different accounts. Receipt cannot precede sending. Between those
instants the asset sits in the in-scope `bedrock:transit` account, preserving
capital. Both legs must be in the package. Transfers spanning statement boundaries
remain blocked until a supported reconciliation can establish both legs.

Corrections append an exact reversal and retain the original. Arbitrary
restatements, partial reversals, transfer reversals and repeated reversals are
unsupported. External-flow reversals retain contribution/redemption classification.
Crypto-to-crypto trades, FX, derivatives, staking-specific events and automatic
corporate-action interpretation are outside this dialect.

## What reconciliation proves

The importer checks file hashes, inventory, parsed row counts, transaction IDs,
scope, identity resolution and exact per-instrument arithmetic:

```text
opening quantity + settled activity = reported closing quantity
```

Identical duplicate rows are counted and skipped; conflicting IDs are errors.
No difference is rounded away. Existing journal openings must match; only new
accounts receive opening seeds. Opening checks, events, closing checks, raw bytes,
receipt, reversal links and coverage windows commit in one SQLite transaction.
A failure rolls back the import. Identical packages return the existing receipt.

Reconciled windows establish coverage for declared accounts from opening through
closing, visible only at or after package availability. Missing accounts or marks
leave NAV unavailable. Later statement availability prevents a historical query
from treating a future statement as information already known at the time.
`--known-at` explicitly permits a retrospective accounting view.

Hashes and arithmetic establish consistency with supplied evidence. They cannot
prove export authenticity, that an omitted account does not exist, or that the
supplied inventory contains every page the provider should have issued. The
lower-level `import-statement` JSON contract remains available; its coverage
assertions do not substitute for settlement receipts.

## Cash-flow-neutral performance

The observations file is an ordered list of `{at, marks}` objects. Each mark uses
the [foundation contract](README.md): stable instrument ID, USD price, event time,
availability and source. Supply opening and ending observations and an observation
at **every external cash-flow timestamp**, including intraday flows. NAV is after
the flow. The BTC mark must match that timestamp exactly; other marks must meet
the existing 300-second freshness rule. No interpolation is performed.

The bridge obtains posted external flows, computes covered NAV, then calculates
unitized USD return, BTC-relative return, active log return and a same-flow BTC
shadow. Fees and dividends affect performance; deposits and withdrawals change
contributed units. Missing observations or nonpositive NAV leave performance
incomplete. Recapitalization requires a new positive-NAV series. The shadow is
frictionless and is not an executable portfolio.

Snapshots, observations, policy and journal source state are identified by hashes.
A journal change during report construction rejects the report for rerun. JSON
retains calculation precision; HTML rounds displayed values and uses percentages
for returns. HTML escapes source text and uses no scripts or external resources.

## Monthly capital proposal

Policy fields are `schema_version: 1`, `as_of`, `planning_month`, `reserve_usd`,
`bills_usd`, `research_usd`, `max_new_capital_usd`, `expected_income_usd` and
`allocation_weights`. Missing required financial knowledge is represented by
`null`, blocking the proposal. Weights sum exactly to one. The planning month
cannot precede the snapshot month. These are explicit principal inputs.

The calculation needs reconciled closing and settlement evidence for every
account at the exact snapshot time. Its waterfall is:

```text
account free cash = max(0, min(settled cash, positive book cash) - total holds)
available capital = max(0, sum(account free cash) - reserve - bills - research)
proposal = min(available capital, explicit new-capital cap), rounded down to cents
```

Liabilities remain in NAV. Payments due must be included in `bills_usd`; a card
balance does not establish its payment schedule. This calculation does not optimize
transfers between banks and brokers. Expected income is displayed separately and
never funds the proposal. Each sleeve allocation rounds down to cents, with the
remainder retained as cash. Unknown settlement, holds, coverage, valuation or
commitments leave proposal amounts unavailable.

This is a manually invoked planning cycle. It creates no recurring job, broker
order, transfer, standing authority or strategy promotion. Actual monthly operation,
account refresh, backup/restore drills, alerting and review remain deployment work.

## First real-account integration

Supply a redacted Coinbase CSV export retaining headers, transaction fields,
dates and internally consistent stable transaction IDs. Reconciliation also needs
opening and closing cash/positions, settled cash, holds, period and exact service
scope. Personal identifiers can be replaced consistently. No login, API secret or
wallet recovery phrase is needed for this step.

Official Coinbase guidance reviewed 2026-09-15 documents statement exports, but
does not establish a universal schema for every service:

- [Coinbase account statements](https://help.coinbase.com/en/coinbase/taxes/tools/statements)
- [Coinbase Capital Markets transaction records](https://help.coinbase.com/en/coinbase/getting-started/getting-started-with-coinbase/transaction-history)

Verify that native mapping before calling the real account reconciled. Forward
observations, a paper OMS, deterministic risk limits, bounded research workers and
independently validated ML follow that gate.
