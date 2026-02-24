# Phase Artifact Index

## Phase 0
- `enclave/gramine/legionforge.manifest.template`
- `enclave/gramine/legionforge-v2-core.manifest.template`
- `enclave/gramine/legionforge-v2-tax.manifest.template`
- `enclave/gramine/legionforge-v2-procurement.manifest.template`
- `enclave/kata/legionforge-kata-pod.yaml`
- `enclave/kata/legionforge-v2-kata-enclaves.yaml`
- `k8s/legionforge-v2-enclaves.yaml`
- `compose/docker-compose.yml`
- `src/legionforge/security/attestation.py`
- `src/legionforge/security/anti_rogue.py`
- `src/legionforge/security/physical_key.py`
- `src/legionforge/security/physical_key_api.py`

## Phase 1
- `src/legionforge/agents/ollama_factory.py`
- `src/legionforge/agents/tradingagents_bridge.py`
- `src/legionforge/orchestrator/langgraph_runtime.py`
- `src/legionforge/rl/envs/finrl_adapter.py`

## Phase 2
- `src/legionforge/agents/personality_schema.json`
- `src/legionforge/agents/legion_core.json`
- `src/legionforge/agents/personality.py`
- `src/legionforge/agents/prompts/forge_lord_prompt.txt`

## Phase 3
- `src/legionforge/warroom/graph.py`
- `src/legionforge/warroom/consensus.py`
- `src/legionforge/warroom/verifier.py`
- `enclave/opa/legionforge_policy.rego`

## Phase 4
- `src/legionforge/rl/pbt_config.py`
- `src/legionforge/rl/deap_engine.py`
- `src/legionforge/rl/self_play.py`
- `src/legionforge/agents/apothecary.py`
- `src/legionforge/data/synthetic/timegan_pipeline.py`
- `src/legionforge/data/synthetic/doppelganger_pipeline.py`

## Phase 5
- `src/legionforge/data/ingestion/yfinance_source.py`
- `src/legionforge/data/ingestion/ccxt_source.py`
- `src/legionforge/data/ingestion/edgar_source.py`
- `src/legionforge/data/ingestion/fred_source.py`
- `src/legionforge/data/ingestion/rss_source.py`
- `src/legionforge/data/osint/nasa_noaa.py`
- `src/legionforge/data/osint/ais.py`
- `src/legionforge/data/context/rlm_chunker.py`
- `src/legionforge/data/context/repl_sandbox.py`

## Phase 6
- `src/legionforge/brokers/base.py`
- `src/legionforge/brokers/alpaca.py`
- `src/legionforge/brokers/ibkr.py`
- `src/legionforge/brokers/bybit.py`
- `src/legionforge/brokers/scaler.py`
- `src/legionforge/execution/trade_gateway.py`
- `src/legionforge/security/sealed_secrets.py`

## Phase 7
- `src/legionforge/dashboard/api.py`
- `src/legionforge/dashboard/redaction.py`
- `src/legionforge/dashboard/telemetry_store.py`
- `src/legionforge/ui/streamlit_app.py`
- `dashboard-next/app/page.tsx`

## Phase 8
- `src/legionforge/security/entropy_monitor.py`
- `src/legionforge/security/kill_switch.py`
- `src/legionforge/orchestrator/supervisor.py`
- `src/legionforge/security/audit.py`

## v6 Additions
- `src/legionforge/v6/constitution.py`
- `src/legionforge/v6/prestige.py`
- `src/legionforge/v6/prestige_schema.json`
- `src/legionforge/v6/phalanx.py`
- `src/legionforge/v6/obsidian.py`
- `src/legionforge/v6/ancestral_vault.py`
- `src/legionforge/v6/tax_legion.py`
- `src/legionforge/v6/procurement.py`
- `src/legionforge/v6/daily_update.py`
- `src/legionforge/orchestrator/langgraph_runtime_v6.py`
- `src/legionforge/orchestrator/v6_daily_cycle.py`
- `src/legionforge/warroom/v6_debate.py`
- `src/legionforge/warroom/prestige_council.py`
- `src/legionforge/warroom/spartan_phalanx_gate.py`
- `src/legionforge/brokers/coinbase_advanced.py`
- `scripts/deploy_v6_macbook_to_4090.sh`
- `scripts/deploy_v6_hetzner_oracle.sh`

## v6.1 Additions
- `src/legionforge/v61/warriors.py`
- `src/legionforge/v61/warrior_schema.json`
- `src/legionforge/v61/prompt_template.py`
- `src/legionforge/v61/prompt_registry.py`
- `src/legionforge/v61/model_state.py`
- `src/legionforge/v61/model_router.py`
- `src/legionforge/orchestrator/v61_daily_cycle.py`
- `src/legionforge/agents/grok_client.py`
- `scripts/run_v61_gates.sh`
- `scripts/deploy_v61_macbook_to_5090.sh`
- `docs/v61_1/README_V61.md`
- `docs/v61_1/SECURITY_PROOF_V61.md`
