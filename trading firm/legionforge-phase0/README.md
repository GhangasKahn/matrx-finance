# LegionForge v6.3 (Built On Phase 0 Scaffold)

This folder extends the clean PR #7 scaffold into a runnable v6.3 pipeline with concrete code for phases 0-8:

- Phase 0: genesis + attestation + Obsidian vault wiring
- Phase 1: deterministic core graph runtime + Ollama/vLLM + 5-role Grok routing
- Phase 2: personality/prestige roster with 50+ unique warrior names and prompts
- Phase 3: Spartan Phalanx 10-layer gate stack
- Phase 4: mandatory genesis hyper-evolution + apothecary flags
- Phase 5: OSINT signal fusion + IBKR/Coinbase-only execution gateway
- Phase 6: NY-specific tax calculations + attested tax updates
- Phase 7: dashboard JSON/HTML + Obsidian export index
- Phase 8: hardening report + MacBook -> RTX 5090 deployment scripts

## Quick start

```bash
cd "/Users/carriefetes/Documents/legion/trading firm/legionforge-phase0"
python3 -m venv .venv
source .venv/bin/activate
pip install -e .[dev]
pytest
legionforge-phase0-bootstrap
legionforge-v63-build --cycle 1
```

Artifacts are written to:

- `artifacts/phase0/` for baseline bootstrap
- `artifacts/v63/phase0` ... `artifacts/v63/phase8` for full v6.3 pipeline output
- `manifests/phase0_manifest.json` ... `manifests/phase8_manifest.json` for per-phase manifests
