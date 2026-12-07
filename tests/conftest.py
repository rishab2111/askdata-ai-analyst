from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from app.config import get_settings
from app.llm.base import LLMResponse, ToolCall, Usage

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "askdata.db"


@pytest.fixture(scope="session")
def db_path() -> Path:
    if not DB.exists():
        from data import clean_load, generate_raw
        generate_raw.main()
        clean_load.main()
    return DB


@pytest.fixture
def settings(db_path, tmp_path):
    return get_settings(db_path=db_path, log_db_path=tmp_path / "log.db")


class ScriptedLLM:
    """A fake LLM that replays a fixed list of responses - lets us test the agent without a GPU or API key."""

    model = "scripted"

    def __init__(self, responses: list[LLMResponse]):
        self.responses = list(responses)
        self.calls: list[dict[str, Any]] = []

    def chat(self, system, messages, tools=None):
        self.calls.append({"system": system, "messages": [dict(m) for m in messages], "tools": tools})
        return self.responses.pop(0)


def tool(name: str, **args) -> LLMResponse:
    return LLMResponse(text="", tool_calls=[ToolCall(id=f"id_{name}", name=name, args=args)],
                       usage=Usage(100, 20), stop_reason="tool_use")


def final(text: str) -> LLMResponse:
    return LLMResponse(text=text, usage=Usage(100, 50))
