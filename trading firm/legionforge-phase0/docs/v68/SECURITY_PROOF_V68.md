# Security Proof Notes (v6.8)

## Added Invariants

1. Broker runtime integrity:
   - Runtime probes record IBKR and Coinbase SDK availability in artifacts used by hardening and zero-trust gates.
2. Paper lifecycle persistence:
   - Every paper fill and resulting position snapshot is persisted to SQLite for auditable replay.
3. Obsidian pre-decision enforcement:
   - Execution still requires query evidence prior to order submission.
4. Multi-step zero-trust expansion:
   - Protocol now includes dedicated checks for SDK readiness and paper-store durability before final consensus.
5. Controlled fallback posture:
   - Deterministic simulation remains allowed only when explicit fallback flags are enabled and hardening checks still pass.

## Residual Risks

- Live broker execution still depends on credentials, API/network availability, and broker-side market session constraints.
- SQLite store is local and should be layered with encrypted storage in production environments.
- Tax outputs are planning simulations and not legal/tax filing advice.
