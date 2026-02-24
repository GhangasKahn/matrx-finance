from __future__ import annotations

from dataclasses import dataclass

import httpx


@dataclass(slots=True)
class LocalLLMConfig:
    base_url: str
    model: str
    temperature: float = 0.7
    top_p: float = 0.95
    timeout_s: float = 12.0
    connect_timeout_s: float = 2.0


class OllamaClient:
    def __init__(self, config: LocalLLMConfig) -> None:
        self.config = config

    def generate(self, prompt: str, system: str | None = None) -> str:
        payload = {
            "model": self.config.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": self.config.temperature,
                "top_p": self.config.top_p,
            },
        }
        if system:
            payload["system"] = system
        timeout = httpx.Timeout(timeout=self.config.timeout_s, connect=self.config.connect_timeout_s)
        response = httpx.post(
            f"{self.config.base_url.rstrip('/')}/api/generate",
            json=payload,
            timeout=timeout,
        )
        response.raise_for_status()
        return response.json().get("response", "")


def create_ollama_client(
    base_url: str,
    model: str,
    temperature: float = 0.7,
    timeout_s: float = 12.0,
    connect_timeout_s: float = 2.0,
) -> OllamaClient:
    return OllamaClient(
        LocalLLMConfig(
            base_url=base_url,
            model=model,
            temperature=temperature,
            timeout_s=timeout_s,
            connect_timeout_s=connect_timeout_s,
        )
    )
