# Next task: verify the first native account export

The [phase-one build](PHASE_ONE.md) implements BEDROCK's explicit CSV contract,
balance reconciliation, the timed journal/valuation bridge and a capital report.
It is validated with synthetic fixtures. A real provider mapping and actual
custody reconciliation remain outstanding.

Goal: map one redacted Coinbase export into the contract and establish exactly
what service, account and period its evidence covers. Do not infer the native
schema or current holdings from the synthetic fixtures.

Required evidence: actual headers and representative rows with stable IDs,
opening/closing cash and positions, period, settlement/hold definitions and provider
scope. Keep identifying data and original exports in ignored local storage. Commit
only synthetic fixtures reproducing the verified format. No credentials are needed
for a file adapter.

Acceptance criteria:

1. Document native columns, cash/fee signs, IDs, posting/settlement timing, statuses,
   pagination and the authoritative source/export used.
2. Preserve original native bytes and hashes alongside the mapped package. Link
   source rows to events; do not silently drop unsupported activity.
3. Map crypto and securities services separately. Unknown inventory or settlement
   stays unknown. Resolve instruments against date-effective identity evidence.
4. Reconcile independently supplied openings, activity and closings against the
   journal. Report unresolved differences and missing evidence.
5. Exercise native duplicates, pending-to-posted transitions, cancelled/rejected
   rows, fees and transfers. Define support for any transfer crossing a statement
   boundary before importing that case.
6. Validate the private account result locally. Publish only de-identified method
   and test evidence in the PR, without account balances or transaction history.
7. Generate the capital report with explicit policy and actual required valuations.
   Missing flow-time NAV/BTC observations remain incomplete; daily prices cannot
   silently substitute for them.

Without an export, refine the contract only where a specific evidence-backed gap
exists; do not claim native integration is complete. Submit a bounded branch/PR
from the current reviewed baseline.

Later milestones: real forward market capture; paper OMS and deterministic risk;
reconciled broker read APIs; bounded research-agent jobs; independent validation;
backup/recovery and monitoring; a separately authorized limited live pilot after
those gates. No live keys, orders or automatic capital promotion belong in the
file-adapter task.
