# Security Proof Notes (v6.7)

## Added Invariants

1. Build integrity repairs:
   - Restored missing modules required for v6.6+ pipeline imports.
2. Obsidian pre-decision enforcement:
   - Every execution decision includes vault evidence + Dataview query string.
3. Paper lifecycle transparency:
   - Paper mode records quote source, modeled slippage, lifecycle states, and position transitions.
4. Tax controls:
   - MTM simulation and TTS checks are explicit and auditable in JSON artifacts.
5. Upgrade safety:
   - Runtime remains M1-first with explicit 5090 handoff profile and script path.

## Residual Risks

- Live broker execution still depends on credentials, API/network availability, and broker-side market session constraints.
- Tax outputs are planning simulations and not legal/tax filing advice.
- If SDKs are unavailable in runtime, adapters gracefully fall back to deterministic simulation receipts.
