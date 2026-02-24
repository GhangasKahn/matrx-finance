from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    env: str = Field(default="dev", alias="LEGIONFORGE_ENV")
    attestation_required: bool = Field(default=True, alias="LEGIONFORGE_ATTESTATION_REQUIRED")
    enclave_id: str = Field(default="core", alias="LEGIONFORGE_ENCLAVE_ID")
    db_path: str = Field(default="./data/legionforge_audit.db", alias="LEGIONFORGE_DB_PATH")
    telemetry_key: str = Field(default="change-me", alias="LEGIONFORGE_TELEMETRY_KEY")
    ollama_url: str = Field(default="http://localhost:11434", alias="LEGIONFORGE_OLLAMA_URL")
    vllm_url: str = Field(default="http://localhost:8000", alias="LEGIONFORGE_VLLM_URL")
    opa_url: str = Field(default="http://localhost:8181", alias="LEGIONFORGE_OPA_URL")
    execution_mode: str = Field(default="shadow", alias="LEGIONFORGE_EXECUTION_MODE")
    min_consensus: int = Field(default=4, alias="LEGIONFORGE_MIN_CONSENSUS")
    live_trading: bool = Field(default=False, alias="LEGIONFORGE_LIVE_TRADING")
    attestation_allowed_platforms: str = Field(
        default="tdx,snp,nitro", alias="LEGIONFORGE_ATTESTATION_ALLOWED_PLATFORMS"
    )
    attestation_measurements_json: str = Field(
        default='{"core":["m-core"],"tax":["m-tax"],"procurement":["m-proc"]}',
        alias="LEGIONFORGE_ATTESTATION_MEASUREMENTS_JSON",
    )
    physical_key_required: bool = Field(default=True, alias="LEGIONFORGE_PHYSICAL_KEY_REQUIRED")
    physical_key_registry_path: str = Field(
        default="./secrets/hardware_keys.json", alias="LEGIONFORGE_PHYSICAL_KEY_REGISTRY"
    )
    physical_key_challenge_ttl_seconds: int = Field(
        default=90, alias="LEGIONFORGE_PHYSICAL_KEY_CHALLENGE_TTL_SECONDS"
    )

    alpaca_api_key: str | None = Field(default=None, alias="ALPACA_API_KEY")
    alpaca_api_secret: str | None = Field(default=None, alias="ALPACA_API_SECRET")
    ibkr_gateway_host: str | None = Field(default=None, alias="IBKR_GATEWAY_HOST")
    ibkr_account_id: str | None = Field(default=None, alias="IBKR_ACCOUNT_ID")
    bybit_api_key: str | None = Field(default=None, alias="BYBIT_API_KEY")
    bybit_api_secret: str | None = Field(default=None, alias="BYBIT_API_SECRET")
    coinbase_api_key: str | None = Field(default=None, alias="COINBASE_API_KEY")
    coinbase_api_secret: str | None = Field(default=None, alias="COINBASE_API_SECRET")
    bank_api_base_url: str | None = Field(default=None, alias="BANK_API_BASE_URL")
    grok_api_key: str | None = Field(default=None, alias="GROK_API_KEY")
    grok_api_url: str = Field(
        default="https://api.x.ai/v1/chat/completions",
        alias="GROK_API_URL",
    )
    grok_model: str = Field(default="grok-4.20", alias="GROK_MODEL")
    flagship_prestige_threshold: float = Field(default=8000.0, alias="LEGIONFORGE_FLAGSHIP_PRESTIGE_THRESHOLD")
    flagship_agent_count: int = Field(default=5, alias="LEGIONFORGE_FLAGSHIP_AGENT_COUNT")
    model_state_db_path: str = Field(
        default="./data/model_state.db",
        alias="LEGIONFORGE_MODEL_STATE_DB_PATH",
    )

    @property
    def db_file(self) -> Path:
        path = Path(self.db_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
