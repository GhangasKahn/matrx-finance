# Security Proof v6

## Invariants
1. Attestation is required for dashboard/API access when enabled.
2. Measurement policies are enclave-scoped (`core`, `tax`, `procurement`).
3. Capability gates deny cross-domain action leakage.
4. Phalanx 10-layer gate can veto any execution request.
5. Live execution can require physical-key authentication.
6. Culling path writes distillation + erasure proofs to ancestral vault artifacts.

## Anti-Rogue Surface
- OPA policy enforces enclave capability boundaries.
- Physical-key challenge API gates sensitive operations.
- Observer endpoints remain read-only and redacted.
