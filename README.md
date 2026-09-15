# LEGIONFORGE

## BEDROCK accounting and research foundation

Start with [the BEDROCK guide](docs/bedrock/README.md) for the implemented Decimal
journal, cash-flow-neutral USD/BTC reporting, public candle capture and historical
paper replay. [Phase one](docs/bedrock/PHASE_ONE.md) adds reconciled statement
packages, a timed return-series bridge, capital planning and an offline report.
Run `python3 scripts/phase_one_example.py` for the synthetic end-to-end example.
Run `python3 scripts/check_bedrock.py` and open
`bedrock.code-workspace` in Cursor. [Cursor/Grok Build setup](docs/bedrock/DEVELOPMENT.md)
shares one development protocol across tools.

This is a development foundation. Legacy broker adapters are contract simulations
and reject live execution. The [repository audit](docs/bedrock/REPOSITORY_AUDIT.md)
documents the gap between existing scaffolding and verified production capability.

## LEGIONFORGE v2 PHASE 0 - ZERO-TRUST ENCLAVE + ANTI-ROGUE + PHYSICAL KEY SKELETON

LegionForge is a multi-agent quant architecture with a strict 3-layer model:
- Layer 1: Directive SOPs in `directives/`
- Layer 2: Neo orchestrator in `src/legionforge/orchestrator/`
- Layer 3: Deterministic execution in `src/legionforge/execution/`

## Folder Structure

```text
.
├── bin/
├── compose/
├── dashboard-next/
├── directives/
├── docker/
├── docs/
├── enclave/
│   ├── gramine/
│   ├── kata/
│   └── opa/
├── k8s/
├── scripts/
├── src/legionforge/
│   ├── agents/
│   ├── brokers/
│   ├── dashboard/
│   ├── data/
│   ├── execution/
│   ├── orchestrator/
│   ├── rl/
│   ├── security/
│   ├── ui/
│   └── warroom/
└── tests/
```

## Quickstart

1. Install dependencies
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

2. Run smoke gates
```bash
./bin/x "python scripts/phase0_smoke.py"
./bin/x "python scripts/phase1_smoke.py"
./bin/x "python scripts/phase2_smoke.py"
./bin/x "python scripts/phase3_smoke.py"
./bin/x "python scripts/phase4_smoke.py"
./bin/x "python scripts/phase5_smoke.py"
./bin/x "python scripts/phase6_smoke.py"
./bin/x "python scripts/phase7_smoke.py"
./bin/x "python scripts/phase8_smoke.py"
```

3. Run phase tests
```bash
./bin/x "pytest -q tests/test_phase0.py"
./bin/x "pytest -q tests/test_phase1.py"
./bin/x "pytest -q tests/test_phase2.py"
./bin/x "pytest -q tests/test_phase3.py"
./bin/x "pytest -q tests/test_phase4.py"
./bin/x "pytest -q tests/test_phase5.py"
./bin/x "pytest -q tests/test_phase6.py"
./bin/x "pytest -q tests/test_phase7.py"
./bin/x "pytest -q tests/test_phase8.py"
```

4. Run telemetry API
```bash
./bin/x "python -m legionforge.dashboard.api"
```

5. Run Streamlit dashboard
```bash
./bin/x "streamlit run src/legionforge/ui/streamlit_app.py --server.port=8501"
```

## Docker Compose (Dev)

```bash
cd compose
docker compose up --build
```

## Phase Mapping

- Phase 0: multi-enclave skeleton (core/tax/procurement) + attestation + capability isolation + physical-key gate + compose + kata
- Phase 1: TradingAgents bridge + LangGraph recursive cycles + FinRL adapter
- Phase 2: warrior personality schema + dynamic prompts + Forge Lord long-form prompt
- Phase 3: War Room debate and consensus + verifier and OPA policy checks
- Phase 4: RLlib PBT config + DEAP mutation + synthetic self-play + Apothecary
- Phase 5: yfinance/CCXT/EDGAR/FRED/RSS and OSINT + recursive context chunking
- Phase 6: sealed secret boot + broker adapters + stage scaler + consensus gate
- Phase 7: Truman dashboard surfaces only equity curve, position map, evolution log
- Phase 8: entropy monitoring + kill switch + restart supervisor + immutable audit

## Security Model

See `docs/SECURITY_PROOF.md` for enforced controls and attack-surface constraints.

## v6 Upgrade

- v6 docs: `docs/v6/README_V6.md`
- v6 security proof: `docs/v6/SECURITY_PROOF_V6.md`
- constitution text: `docs/constitution/LEGIONFORGE_CONSTITUTION.md`
- v6 directives: `directives/v6/phase0.md` ... `directives/v6/phase8.md`

Run v6 gates:

```bash
./bin/x "bash scripts/run_v6_gates.sh"
```

Run v6 daily cycle:

```bash
./bin/x "python -m legionforge.main run-v6-daily-cycle"
```

## v6.1 Upgrade

- v6.1 docs: `docs/v61_1/README_V61.md`
- v6.1 security proof: `docs/v61_1/SECURITY_PROOF_V61.md`
- v6.1 directives: `directives/v61_1/phase0.md` ... `directives/v61_1/phase8.md`

Run v6.1 gates:

```bash
./bin/x "bash scripts/run_v61_gates.sh"
```

Run v6.1 daily cycle:

```bash
./bin/x "PYTHONPATH=src python -m legionforge.main run-v61-daily-cycle"
```
