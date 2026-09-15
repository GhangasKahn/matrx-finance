# Initial validation — 2026-09-15

Local environment: Python 3.12.14, SQLite 3.53.1.

| Check | Observed result |
| --- | --- |
| `python3 scripts/check_bedrock.py` | 40 tests passed. Standard-library suite; no model, broker or database-server credentials required. |
| Statement import, snapshot and benchmark CLI | Completed using the checked-in, explicitly synthetic contract fixtures. Import provenance and incomplete-state fields were present. |
| Historical replay CLI | Two runs over the same 10-bar synthetic contract fixture produced identical JSON; 7 simulated fills. This checks determinism, not trading performance. |
| Fixture replay output hash | `302910fcaa0c4dd2e2eed96c4eff82db26cacfd1f0d0b6af92415f8d750be1f0` for the local verification report. Generated data remains outside Git. |
| Public Coinbase Exchange capture | Two read-only requests for the June–August 2026 BTC daily window timed out in the build environment. No real market capture/replay was verified and no replacement prices were fabricated. |
| Legacy broker stubs | Tests confirm that LIVE is rejected even when constructor credentials are nonempty. Paper responses say that no order was sent. |
| Legacy application suite | Not run: its optional service/ML dependencies were not installed. This change does not claim repository-wide validation. |
| Cursor / Grok Build | Executables absent in the build session. Project instructions, workspace tasks and official setup commands supplied; actual authentication and agent runs not verified. |
| GitHub Actions | Workflow added for Python 3.12 and 3.13. Consult the pull request checks for the remote result; this file records local evidence. |

The tests cover balanced Decimal postings, concurrent duplicate imports, rollback
on conflict, append-only rows, unknown coverage, negative liability balances,
synthetic split accounting, fees versus contributions, timestamp visibility,
stale/future/conflicting marks, unitization, BTC-shadow exhaustion, no-look-ahead
signals, prefix invariance, cost effects, input hashes and capture failure behavior.

Remaining evidence includes provider export normalization, custody reconciliation,
real public-data connectivity, forward paper observations, calibrated costs,
security-master correctness, a durable OMS/risk service, fault recovery and a
reviewed capital mandate. This milestone does not establish production readiness.
