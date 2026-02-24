# LegionForge Phase 0

This folder contains a runnable, tested Phase 0 implementation for:

- Constitution artifacts
- Prestige schema and ledger logic
- God-tier genesis protocol skeleton
- Attested Obsidian telemetry export

## Quick start

```bash
cd "/Users/carriefetes/Documents/trading firm/legionforge-phase0"
python3 -m venv .venv
source .venv/bin/activate
pip install -e .[dev]
pytest
legionforge-phase0-bootstrap
```

Bootstrap output is written under `artifacts/phase0/`.
