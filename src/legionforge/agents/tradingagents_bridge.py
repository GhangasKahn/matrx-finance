from __future__ import annotations

from dataclasses import dataclass

from legionforge.agents.ollama_factory import OllamaClient


@dataclass(slots=True)
class TradingSignal:
    symbol: str
    side: str
    confidence: float
    rationale: str


class TradingAgentsBridge:
    """Drop-in replacement surface for TradingAgents provider hooks."""

    def __init__(self, llm: OllamaClient) -> None:
        self.llm = llm

    def analyze(self, symbol: str, market_snapshot: dict[str, object]) -> TradingSignal:
        prompt = (
            "You are a trading research analyst. "
            "Return JSON keys: side (BUY/SELL/HOLD), confidence (0..1), rationale.\n"
            f"Symbol: {symbol}\nSnapshot: {market_snapshot}"
        )
        try:
            raw = self.llm.generate(prompt)
        except Exception as exc:
            return TradingSignal(
                symbol=symbol,
                side="HOLD",
                confidence=0.0,
                rationale=f"llm_unavailable:{exc}",
            )
        # Defensive parse: if malformed, fall back to HOLD.
        try:
            data = __import__("json").loads(raw)
            side = str(data.get("side", "HOLD")).upper()
            confidence = float(data.get("confidence", 0.0))
            rationale = str(data.get("rationale", "model output parse failed"))
        except Exception:
            side, confidence, rationale = "HOLD", 0.0, f"raw:{raw[:300]}"
        return TradingSignal(symbol=symbol, side=side, confidence=confidence, rationale=rationale)
