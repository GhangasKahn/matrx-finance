# Implementation audit — 2026-09-15

Inspected baseline: `a27423b3eb657169b03410317d885196b3fd9872` in
`GhangasKahn/matrx-finance`. This is a targeted source review, not a security
certification or a complete audit of every historical version.

| Area | Source evidence at baseline | Consequence for BEDROCK |
| --- | --- | --- |
| Broker adapters | `brokers/alpaca.py`, `brokers/ibkr.py`, and `brokers/coinbase_advanced.py` create UUIDs and return accepted responses without any broker request. Supplying strings for credentials can produce accepted LIVE results. | This change makes every legacy stub reject LIVE and labels other responses as contract simulations. No real integration is claimed. |
| Gateway | `execution/trade_gateway.py` exposes `can_execute` separately from `route`; the routing call itself does not require the result of the gate. | Do not reuse it as a production enforcement boundary. A durable risk/OMS/dispatch transaction is a later milestone. |
| RL environment | `rl/envs/finrl_adapter.py` returns random observations and random rewards; actions do not drive market-based rewards. | This is a simulator scaffold. Its runs are not evidence of a trading policy. |
| Synthetic data | `data/synthetic/timegan_pipeline.py` generates seeded random returns with NumPy rather than fitting a TimeGAN. | Treat its output as synthetic fixtures; no learned distribution claim. |
| Self-play | `rl/self_play.py` generates panels but does not use those panels to price the population's actions in the shown method. | No calibrated market self-play has been established. |
| Accounting | Targeted searches found telemetry and model/audit SQLite storage, but no Decimal account journal or cash-flow-neutral BTC benchmark in the Python source. | Add a dedicated accounting core with balanced postings and data provenance. |
| Existing tests | 27 legacy test files exist; inspected tests include configuration, object-shape and simulation smoke checks. | Add financial invariants and replay causality checks. Legacy tests require a separate dependency environment. |
| Development | No root AGENTS.md, Cursor project rules or GitHub Actions directory existed in the inspected baseline. | Add shared instructions, an editor workspace and a focused CI gate. |

The new foundation is intentionally a local SQLite research implementation. It
does not implement broker reconciliation, market-calendar/security-master
services, corporate-action interpretation, online agent workers, distributed
leases, or production order management. Those are concrete remaining tasks.

The original protocol's personal financial inputs and source conversation are
not included in this public repository. All checked-in sample account data is
explicitly synthetic. No personal account was connected during this build.
