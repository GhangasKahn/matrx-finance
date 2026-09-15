# Next task: normalized statement adapters and reconciliation

Goal: move from the working canonical journal to trustworthy account truth, using
an actual redacted export format chosen by the principal. Until that format is
provided, implement against explicitly synthetic examples of the documented
format; do not guess the user's account schema or current holdings.

Deliver one adapter, a reconciliation report, and a CLI flow. Keep the adapter
read-only and separate from the ledger's accounting rules.

Acceptance criteria:

1. Preserve original statement bytes, source hashes and all external transaction
   IDs. Normalize columns using the provider's real documentation or export.
2. Explicitly record statement account, period, currency, source coverage and
   broker scope. Crypto coverage cannot silently stand in for an equities account.
3. Reconcile opening balance plus activity to ending cash and positions. Display
   unresolved differences; no unmatched row disappears or becomes zero.
4. Handle pending versus settled items and internal transfers without counting a
   second deposit or granting spendable cash from an expected contribution.
5. Require date-effective security identity. Ambiguous/reused symbols remain
   unresolved. Do not use ticker-only history joins for corporate securities.
6. Test duplicates, corrections, missing pages, transfer pairs, precision, fees,
   dividends, split adjustments and unsupported event types using explicit fixtures.
7. Link the output to a coverage assertion only after reconciliation. A malformed
   or incomplete source cannot overwrite an earlier source or mark the book complete.
8. Build the return-series bridge only when NAV/BTC observations exist at external
   flow timestamps. Fail incomplete instead of assigning intraday flows to an
   arbitrary daily close.

Do not add live keys, execute a daily orchestrator, retrain a model or promote
capital as part of this task. Submit a bounded branch/PR with tests and evidence.

Later milestones: real forward market capture; paper OMS and deterministic risk;
reconciled broker read APIs; bounded research-agent jobs; independent validation;
only then a separately authorized, limited live pilot.
