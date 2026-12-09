"""Settings, read from environment variables (or a .env file)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

DEFAULT_MODELS = {"ollama": "gemma4:e4b", "anthropic": "claude-opus-5-5"}


@dataclass
class Settings:
    provider: str = field(default_factory=lambda: os.getenv("LLM_PROVIDER", "ollama").lower())
    model: str = field(default_factory=lambda: os.getenv("LLM_MODEL", ""))
    db_path: Path = field(default_factory=lambda: Path(os.getenv("DB_PATH", ROOT / "data" / "askdata.db")))
    log_db_path: Path = field(default_factory=lambda: Path(os.getenv("LOG_DB_PATH", ROOT / "logs" / "query_log.db")))
    ollama_host: str = field(default_factory=lambda: os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434"))
    max_rows: int = field(default_factory=lambda: int(os.getenv("MAX_ROWS", "200")))
    query_timeout_s: float = field(default_factory=lambda: float(os.getenv("QUERY_TIMEOUT_S", "5")))
    prompt_version: str = field(default_factory=lambda: os.getenv("PROMPT_VERSION", "v1"))
    max_agent_steps: int = field(default_factory=lambda: int(os.getenv("MAX_AGENT_STEPS", "8")))
    # "demo" = the built-in e-commerce store; "upload" = tables built from the user's own files
    dataset: str = "demo"
    currency: str = "INR"

    def __post_init__(self) -> None:
        if not self.model:
            self.model = DEFAULT_MODELS.get(self.provider, "")


def get_settings(**overrides) -> Settings:
    s = Settings()
    for k, v in overrides.items():
        if v is not None:
            setattr(s, k, v)
    if "provider" in overrides and "model" not in overrides:
        s.model = os.getenv("LLM_MODEL") or DEFAULT_MODELS.get(s.provider, "")
    return s
