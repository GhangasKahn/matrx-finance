# LegionForge v6.6 Phase Map (M1 8GB Optimized)

This document captures v6.6 upgrades layered on the merged PR #8 scaffold.

## Phase 0 Extension

- God-tier genesis remains mandatory at prestige `> 4000`
- Obsidian remains mandatory pre-decision source of truth
- Existing 55-warrior roster is reused and re-exported as the naming artifact

## Phase 1

- Added M1 8GB optimization profile with:
  - MLX acceleration requirement
  - 7B-13B local models only
  - Q3/Q4 quantization validation
  - Dynamic layer offload + small-batch continuous batching
- Added memory guard and auto-throttle near `7.5 GB`
- Added explicit RTX 5090 upgrade profile artifact for one-line hardware cutover

## Phase 2

- Kept 55 fully unique warrior names from the existing roster
- Re-exported full `agent_naming_section.md` with all prompts

## Phase 3

- Spartan Phalanx 10-layer gate with Obsidian evidence trace

## Phase 4

- Governance nodes remain enforced:
  - Forge Lord
  - Prestige Council
  - Apothecary
- Mandatory genesis runs through governance audit records

## Phase 5

- Paper path is default
- IBKR routing enforces paper port (`7497`)
- Coinbase routing enforces sandbox mode flag
- Obsidian evidence remains mandatory prior to execution

## Phase 6

- NY-specific tax ledger and attested updates

## Phase 7

- Dashboard includes Obsidian query index and sample query interface output

## Phase 8

- Hardening suite expanded with M1-specific checks and paper/sandbox gates
- Zero-trust protocol expanded to include memory-throttle and paper/sandbox isolation checks
- MacBook M1 -> RTX 5090 handoff remains scripted
