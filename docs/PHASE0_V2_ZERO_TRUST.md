# LEGIONFORGE v2 PHASE 0 — ZERO-TRUST ENCLAVE + ANTI-ROGUE + PHYSICAL KEY SKELETON

## Scope
Phase 0 v2 establishes foundational security boundaries:
- Multi-enclave segmentation (`core`, `tax`, `procurement`)
- Enclave-identity attestation (platform + measurement + enclave ID)
- Capability-based policy isolation (OPA + local capability gate)
- Physical hardware-key challenge-response stub for kill/safe-scale workflows
- Read-only telemetry with strict redaction and attestation gate

## Key Files
- `enclave/gramine/legionforge-v2-core.manifest.template`
- `enclave/gramine/legionforge-v2-tax.manifest.template`
- `enclave/gramine/legionforge-v2-procurement.manifest.template`
- `enclave/kata/legionforge-v2-kata-enclaves.yaml`
- `k8s/legionforge-v2-enclaves.yaml`
- `compose/docker-compose.yml`
- `src/legionforge/security/attestation.py`
- `src/legionforge/security/anti_rogue.py`
- `src/legionforge/security/physical_key.py`
- `src/legionforge/security/physical_key_api.py`
- `src/legionforge/security/kill_switch.py`
- `src/legionforge/dashboard/api.py`
- `enclave/opa/legionforge_policy.rego`

## Security Invariants
1. No attestation -> no telemetry
2. Unknown measurement/platform -> reject
3. Enclave without capability -> deny action
4. Live-path policy can require physical key authentication
5. Emergency override attempts without valid key are treated as hostile and trigger kill-switch

## Dev Run
```bash
./bin/x "python -m legionforge.security.physical_key_api"
./bin/x "python -m legionforge.dashboard.api"
./bin/x "pytest -q tests/test_phase0.py"
```

## Notes
- Physical-key API is a software stub for hardware-backed challenge-response integration.
- Production binding should swap `HardwareKeyRegistry` secret storage to HSM-backed material.
- This phase intentionally avoids exposing privileged control APIs in the dashboard plane.
