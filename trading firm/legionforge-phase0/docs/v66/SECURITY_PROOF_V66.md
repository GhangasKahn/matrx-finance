# Security Proof Notes (v6.6)

## Added Invariants

1. M1 hardware profile integrity:
   - MLX must be selected for local acceleration.
   - Local model classes are constrained to quantized 7B-13B.
2. Memory guard and auto-throttle:
   - Runtime monitors memory usage and reduces batch pressure as usage approaches 7.5GB.
3. Paper/sandbox execution isolation:
   - IBKR paper routing and Coinbase sandbox routing remain enforced in the execution gateway.
4. Existing zero-trust continuity:
   - Sealed secrets, attestation, broker allowlist, and encrypted model-state remain mandatory.
5. Upgrade-path integrity:
   - RTX 5090 profile remains validated and exported as a controlled future hardware migration path.

## Residual Risks

- Live broker routing still depends on external credentials and network availability.
- Memory telemetry uses process-level RSS, which is conservative but not a full system-wide pressure metric.
- Operators must complete compliance review before any move from paper to live execution.
