from legionforge_phase0.phase1_core import (
    CoreLangGraphRuntime,
    GraphState,
    ModelEndpoint,
    ModelRouter,
)


def test_router_sends_flagship_to_grok() -> None:
    router = ModelRouter(
        endpoints=[
            ModelEndpoint("o", "ollama", "m1", 8192, 4096),
            ModelEndpoint("v", "vllm", "m2", 32768, 8192),
            ModelEndpoint("g", "grok", "grok-4.20", 128000, 16000, is_remote=True),
        ]
    )
    decision = router.route("agent-1", "Forge Lord", estimated_tokens=100, latency_budget_ms=900)
    assert decision.endpoint_id == "g"


def test_graph_runtime_approves_valid_state() -> None:
    runtime = CoreLangGraphRuntime()
    result = runtime.run(GraphState(symbol="AAPL", signal_strength=0.7, confidence=0.7, max_loss_usd=1000))
    assert result["approved"]
