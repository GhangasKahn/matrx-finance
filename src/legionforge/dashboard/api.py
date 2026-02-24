from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, WebSocket

from legionforge.config import get_settings
from legionforge.dashboard.telemetry import load_redacted_telemetry
from legionforge.security.anti_rogue import CapabilityGate
from legionforge.security.attestation import (
    AttestationBundle,
    AttestationVerifier,
    decode_measurement_policy,
    parse_attestation,
)

settings = get_settings()
app = FastAPI(title="LegionForge Attested Telemetry API")

allowed_platforms = {
    item.strip().lower()
    for item in settings.attestation_allowed_platforms.split(",")
    if item.strip()
}
verifier = AttestationVerifier(
    shared_key=settings.telemetry_key,
    allowed_platforms=allowed_platforms,
    allowed_measurements=decode_measurement_policy(settings.attestation_measurements_json),
)
capability_gate = CapabilityGate()

telemetry_path = Path("artifacts/hud/telemetry.json")
daily_update_path = Path("artifacts/v6/daily_update.json")
obsidian_manifest_path = Path("artifacts/v6/obsidian_manifest.json")
daily_update_path_v61 = Path("artifacts/v61/daily_update.json")
obsidian_manifest_path_v61 = Path("artifacts/v61/obsidian_manifest.json")
daily_update_path_v61_1 = Path("artifacts/v61_1/daily_update.json")
obsidian_manifest_path_v61_1 = Path("artifacts/v61_1/obsidian_manifest.json")


def _read_json(path: Path) -> dict[str, object] | None:
    if not path.exists() or not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _verify_attestation(attestation_header: str | None) -> AttestationBundle:
    if not settings.attestation_required:
        return AttestationBundle(
            quote="dev",
            nonce="dev",
            timestamp="1970-01-01T00:00:00+00:00",
            platform="dev",
            measurement="dev",
            signature="dev",
            enclave_id=settings.enclave_id,
        )

    if not attestation_header:
        raise HTTPException(status_code=401, detail="missing attestation header")

    try:
        bundle = parse_attestation(attestation_header)
    except Exception as exc:  # pragma: no cover
        raise HTTPException(status_code=401, detail="invalid attestation payload") from exc

    if not verifier.verify(bundle):
        raise HTTPException(status_code=401, detail="attestation verification failed")

    return bundle


def _enforce_read_access(attestation_header: str | None) -> None:
    bundle = _verify_attestation(attestation_header)
    if not capability_gate.allow(bundle.enclave_id, "TELEMETRY_WRITE"):
        raise HTTPException(status_code=403, detail="capability denied")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "enclave": settings.enclave_id}


@app.get("/telemetry")
def telemetry(x_attestation: str | None = Header(default=None)) -> dict[str, object]:
    _enforce_read_access(x_attestation)
    return load_redacted_telemetry(telemetry_path)


@app.get("/daily-update")
def daily_update(x_attestation: str | None = Header(default=None)) -> dict[str, object]:
    _enforce_read_access(x_attestation)
    for candidate in (daily_update_path_v61_1, daily_update_path_v61, daily_update_path):
        payload = _read_json(candidate)
        if payload is not None:
            return payload
    return {"status": "pending"}


@app.get("/obsidian-export-info")
def obsidian_export_info(x_attestation: str | None = Header(default=None)) -> dict[str, object]:
    _enforce_read_access(x_attestation)
    for candidate in (obsidian_manifest_path_v61_1, obsidian_manifest_path_v61, obsidian_manifest_path):
        payload = _read_json(candidate)
        if payload is not None:
            return payload
    return {"status": "pending"}


@app.websocket("/telemetry/ws")
async def telemetry_ws(websocket: WebSocket) -> None:
    await websocket.accept()
    await websocket.send_json(load_redacted_telemetry(telemetry_path))
    await websocket.close()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("legionforge.dashboard.api:app", host="0.0.0.0", port=9001, reload=False)
