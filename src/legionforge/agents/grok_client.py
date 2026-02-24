from __future__ import annotations

from dataclasses import dataclass

import httpx


@dataclass(slots=True)
class GrokConfig:
    api_key: str
    model: str
    api_url: str
    temperature: float = 0.35


class GrokClient:
    """Minimal Grok chat-completions client for flagship routing."""

    def __init__(self, cfg: GrokConfig) -> None:
        self.cfg = cfg

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        headers = {
            "Authorization": f"Bearer {self.cfg.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.cfg.model,
            "temperature": self.cfg.temperature,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        response = httpx.post(self.cfg.api_url, headers=headers, json=payload, timeout=60)
        response.raise_for_status()
        data = response.json()
        return str(data.get("choices", [{}])[0].get("message", {}).get("content", ""))
