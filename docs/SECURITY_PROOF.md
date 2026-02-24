# Security Proof (Runtime Confidentiality)

## Claim
Human operators cannot access prompts, model internals, private strategy code paths, or raw logs while enclave policy is enforced.

## Enforcement Points
1. Gramine manifest restricts mounted paths and network destinations.
2. Telemetry API requires attestation header verification before any payload release.
3. Dashboard payload is redacted by allow-list (`equity_curve`, `position_map`, `evolution_log`, `status`, `timestamp`).
4. OPA policy denies execution if attestation or consensus requirements fail.
5. Immutable SQLite hash chain records event ordering and tamper-evident state transitions.
6. Kill-switch halts runtime when attestation/policy/entropy checks fail.
7. No interactive shell is exposed by default deployment manifests.

## Residual Risks
- Host root compromise can still deny service; confidentiality relies on enclave guarantees.
- Misconfiguration of telemetry key distribution can weaken attestation verification.
- Third-party broker credentials remain sensitive until sealed secret injection is fully hardware-backed.

## Verification Steps
- Validate `/telemetry` rejects requests without `x-attestation`.
- Validate OPA denies when `consensus_votes < min_consensus`.
- Validate dashboard output excludes unknown/internal keys.
- Validate audit hash chain continuity after runtime events.
