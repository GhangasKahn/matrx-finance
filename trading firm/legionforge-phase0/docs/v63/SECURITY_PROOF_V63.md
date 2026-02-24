# Security Proof Notes (v6.3)

This note documents the zero-trust model implemented in this scaffold extension.

## Threat Model

- Untrusted operator shell (observer-only access)
- Potential model endpoint drift
- Unauthorized broker routing
- Tampering with artifacts or telemetry files

## Implemented Controls

1. Boot/runtime attestation:
   - `ZeroTrustPolicy` requires confidential runtime claims.
   - `BootEvidence` is verified before phase execution.
2. Signed exports:
   - `build_measurement` + `sign_measurement` + `verify_envelope`.
   - Manifests track SHA-256 hash for every critical artifact.
3. Runtime isolation policy:
   - Local inference locked to open-source runtimes (`ollama`, `vllm`).
   - Non-local Grok route is restricted to five explicit flagship roles.
4. Execution control:
   - Broker allowlist hard-coded to `ibkr` and `coinbase`.
   - Spartan Phalanx gates block unattested runtime or policy drift.
5. Secrets posture:
   - Hardening checks enforce sealed secrets requirement.

## Residual Risks

- Real enclave verification still depends on external attestation infrastructure.
- This scaffold validates deterministic policy logic but does not replace hardware TPM/TEE validation.
- Deployment scripts use SSH/rsync placeholders and should be bound to production key management.
