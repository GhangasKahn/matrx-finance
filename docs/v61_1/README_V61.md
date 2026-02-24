# LEGIONFORGE v6.1

## Core Delta from v6
- 50+ unique warrior identities with dedicated prompt instances.
- Flagship multi-LLM routing: local Ollama/vLLM for core cohort, Grok 4.20 for top prestige high-stakes paths.
- Persisted model-state table supports model swaps without losing memory/performance references.
- v6.1 observer artifacts include prompt registry metadata and v61 cycle exports.

## Run
```bash
./bin/x "bash scripts/run_v61_gates.sh"
./bin/x "PYTHONPATH=src python -m legionforge.main run-v61-daily-cycle"
```
