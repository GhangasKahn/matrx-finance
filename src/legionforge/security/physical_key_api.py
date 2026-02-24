from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from legionforge.config import get_settings
from legionforge.security.physical_key import HardwareKeyRegistry, bootstrap_local_registry

settings = get_settings()
registry_path = Path(settings.physical_key_registry_path)
bootstrap_local_registry(registry_path)
registry = HardwareKeyRegistry(registry_path, ttl_seconds=settings.physical_key_challenge_ttl_seconds)
app = FastAPI(title="LegionForge Physical Key Gate")


class ChallengeRequest(BaseModel):
    key_id: str
    operation: str


class VerifyRequest(BaseModel):
    key_id: str
    nonce: str
    response_b64: str


@app.post("/challenge")
def issue_challenge(req: ChallengeRequest) -> dict[str, str]:
    try:
        challenge = registry.issue_challenge(req.key_id, req.operation)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "key_id": challenge.key_id,
        "operation": challenge.operation,
        "nonce": challenge.nonce,
        "issued_at": challenge.issued_at,
        "expires_at": challenge.expires_at,
    }


@app.post("/verify")
def verify_response(req: VerifyRequest) -> dict[str, bool]:
    return {"valid": registry.verify_response(req.key_id, req.nonce, req.response_b64)}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("legionforge.security.physical_key_api:app", host="0.0.0.0", port=9010, reload=False)
