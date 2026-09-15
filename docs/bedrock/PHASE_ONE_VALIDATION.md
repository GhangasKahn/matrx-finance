# Phase-one validation evidence

Local validation completed on 2026-09-15 with Python 3.12.14 and SQLite 3.53.1.
This covers the BEDROCK package and the foundation's legacy-broker boundaries,
not the optional ML/application stack or a real account integration.

| Check | Result |
| --- | --- |
| `python3 scripts/check_bedrock.py` | 74 tests passed: 40 foundation tests and 34 phase-one tests |
| `python3 scripts/phase_one_example.py` | Complete synthetic reconciliation, journal import, JSON and offline HTML |
| Individual `phase-one-report` CLI | JSON and HTML identical to the example script outputs |
| `python3 bin/bedrock doctor` | Loads without optional dependencies; live execution disabled |
| Ruff 0.16.7 on changed Python modules, new tests and example script | Passed |
| `git diff --check` | Passed |

The GitHub workflow also runs the test suite, doctor and end-to-end fixture example
on Python 3.12 and 3.13. Its actual results are attached to the phase-one pull
request; local success alone is not evidence that remote CI has completed.

## Financial invariants exercised

Tests verify exact opening/activity/closing arithmetic, original byte and ID
preservation, duplicate handling, conflicting IDs, missing files, wrong hashes,
row counts, partial sources, unsupported activity, and rollback when the final
closing check fails inside the write transaction.

The statement cases include explicit fees without a second debit, dividends,
date-effective symbol reuse, split quantity adjustments, exact reversals, repeated
reversal rejection across packages, pending-to-posted transitions, rejection of
posted-to-pending regression and prevention of reseeding existing openings.

Transfer cases preserve total capital while cash is in transit and block unmatched
legs. Capital cases exclude pending income, protect declared reserve/bills/research,
respect the capital cap, reject understated holds or overstated settled cash,
leave unknown policy/settlement unavailable, disclose shortfalls and retain
fractional allocation remainders as cash.

Return cases use journal-derived flows and exact-time BTC observations, block
missing flow valuations, exclude future statement coverage, reject journal changes
during reporting and preserve the cash report when unitization cannot continue
through zero or nonpositive pre-flow NAV. Repeated reports match under a changed
caller's Decimal context. HTML escapes imported text.

## Reproducible synthetic result

The committed fixture produces ending NAV of $1,121, free settled cash of $930 and
an $80 capital proposal split $60/$20. These are arithmetic test outcomes, not user
balances, a market-data backtest or investment recommendations. The report ID is:

```text
06033964b0a7a88dbb28985e2f3c8656cb62f760f36ce7586ea1136c2b0dcd14
```

The example command writes outputs under ignored `artifacts/bedrock/`; source
fixtures and generation code are versioned. Calculation JSON retains precision;
the HTML display rounds values. Browser-based visual QA was not performed.

## Evidence still required

No actual Coinbase export, independently verified account inventory, custody
balance or settlement definition was available for this build. The adapter is
the documented BEDROCK interchange contract, not a guessed native provider parser.
Source authenticity and completeness still require independent account evidence.

No live account access, orders, transfers, market-data connection, scheduled
monthly service, production backup/restore exercise, model training or validated
alpha was tested here. The prior public-data capture network timeout remains
unresolved and was not retried as part of this account-file increment.

Cursor and Grok executables are absent in this build environment. Shared project
rules, workspace tasks and checkout instructions are present, but actual desktop
sessions and CLI authentication remain unverified. See [the next task](NEXT_TASK.md)
for the native export acceptance criteria.
