from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
import tempfile


@dataclass(slots=True)
class DistillationArtifact:
    agent_id: str
    innovation_summary: str
    embedding_hash: str
    created_at: str


@dataclass(slots=True)
class ErasureProof:
    agent_id: str
    proof_hash: str
    erased_at: str


class AncestralVault:
    """Stores distilled knowledge and cryptographic erasure proofs."""

    def __init__(self, vault_dir: Path) -> None:
        self.vault_dir = vault_dir
        self.vault_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _safe_write(path: Path, payload: dict[str, object]) -> Path:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            return path
        except OSError:
            fallback_root = Path(tempfile.gettempdir()) / "legionforge" / "ancestral_vault"
            fallback_root.mkdir(parents=True, exist_ok=True)
            fallback = fallback_root / path.name
            fallback.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            return fallback

    def distill(self, agent_id: str, innovations: list[str]) -> DistillationArtifact:
        summary = " | ".join(innovations)
        embedding_hash = hashlib.sha256(summary.encode("utf-8")).hexdigest()
        artifact = DistillationArtifact(
            agent_id=agent_id,
            innovation_summary=summary,
            embedding_hash=embedding_hash,
            created_at=datetime.now(UTC).isoformat(),
        )
        path = self.vault_dir / f"distilled-{agent_id}.json"
        self._safe_write(path, asdict(artifact))
        return artifact

    def erase(self, agent_id: str) -> ErasureProof:
        ts = datetime.now(UTC).isoformat()
        proof_hash = hashlib.sha256(f"{agent_id}:{ts}:ERASED".encode("utf-8")).hexdigest()
        proof = ErasureProof(agent_id=agent_id, proof_hash=proof_hash, erased_at=ts)
        path = self.vault_dir / f"erasure-{agent_id}.json"
        self._safe_write(path, asdict(proof))
        return proof
