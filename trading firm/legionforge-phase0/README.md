# LegionForge v6.9 (Built On Phase 0 Scaffold)

This folder extends the merged PR #8 scaffold into a runnable v6.9 pipeline with concrete code for phases 0-8:

- Phase 0: genesis + attestation + Obsidian vault wiring
- Phase 1: deterministic core graph runtime + Ollama/vLLM + 5-role Grok routing + encrypted model-state store + M1 8GB profile + auto-throttle + memory guard log + RTX 5090 upgrade profile
- Phase 2: personality/prestige roster with 50+ unique warrior names and prompts
- Phase 3: Spartan Phalanx 10-layer gate stack
- Phase 4: mandatory genesis hyper-evolution + governance nodes (Forge Lord, Prestige Council, Apothecary)
- Phase 5: OSINT signal fusion + IBKR paper/Coinbase sandbox adapter wiring + paper lifecycle simulation (quote, slippage, state transitions, positions) + persistent paper ledger store + broker runtime readiness snapshot + Dataview evidence enforcement + SQLCipher-ready store path
- Phase 6: NY-specific tax calculations + §475 MTM simulation + TTS qualification + QBI + quarterly estimates + attested tax updates
- Phase 7: dashboard JSON/HTML + Obsidian export index
- Phase 8: hardening report + MacBook -> RTX 5090 deployment scripts + expanded 19-step zero-trust checks

## Quick start

```bash
cd "/Users/carriefetes/Documents/legion/trading firm/legionforge-phase0"
python3 -m venv .venv
source .venv/bin/activate
pip install -e .[dev,brokers]
pip install -r requirements.txt
./deploy/v69_model_pulls.sh
pytest
legionforge-phase0-bootstrap
legionforge-v63-build --cycle 1
legionforge-v64-build --cycle 1
legionforge-v65-build --cycle 1
legionforge-v66-build --cycle 1
legionforge-v67-build --cycle 1
legionforge-v68-build --cycle 1
legionforge-v69-build --cycle 1
```

Artifacts are written to:

- `artifacts/phase0/` for baseline bootstrap
- `artifacts/v63/phase0` ... `artifacts/v63/phase8` for full v6.3 pipeline output
- `artifacts/v64/phase0` ... `artifacts/v64/phase8` for full v6.4 pipeline output
- `artifacts/v65/phase0` ... `artifacts/v65/phase8` for full v6.5 pipeline output
- `artifacts/v66/phase0` ... `artifacts/v66/phase8` for full v6.6 pipeline output
- `artifacts/v67/phase0` ... `artifacts/v67/phase8` for full v6.7 pipeline output
- `artifacts/v68/phase0` ... `artifacts/v68/phase8` for full v6.8 pipeline output
- `artifacts/v69/phase0` ... `artifacts/v69/phase8` for full v6.9 pipeline output
- `manifests/phase0_manifest.json` ... `manifests/phase8_manifest.json` for per-phase manifests
