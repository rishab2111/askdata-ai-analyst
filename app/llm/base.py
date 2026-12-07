"""
A tiny provider-neutral interface for chat LLMs with tool calling.

The rest of the app only talks to `LLMProvider.chat()`, so switching between a
free local model (Ollama) and Claude is one setting.

Neutral message format:
    {"role": "user", "content": "..."}
    {"role": "assistant", "content": "...", "tool_calls": [ToolCall, ...], "raw": <provider-native>}
    {"role": "tool", "tool_call_id": "...", "name": "...", "content": "..."}

Neutral tool format:
    {"name": "...", "description": "...", "parameters": <JSON schema>}
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

# USD per 1M tokens (input, output). Local models are free.
PRICES = {
    "claude-opus-5-5": (4.00, 20.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
}


@dataclass
class ToolCall:
    id: str
    name: str
    args: dict[str, Any]


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0

    def __iadd__(self, other: "Usage") -> "Usage":
        self.input_tokens += other.input_tokens
        self.output_tokens += other.output_tokens
        return self


@dataclass
class LLMResponse:
    text: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    usage: Usage = field(default_factory=Usage)
    stop_reason: str = "end_turn"
    raw: Any = None  # provider-native assistant content, sent back unchanged next turn

    def as_message(self) -> dict[str, Any]:
        return {"role": "assistant", "content": self.text, "tool_calls": self.tool_calls, "raw": self.raw}


class LLMProvider(Protocol):
    model: str

    def chat(self, system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None
             ) -> LLMResponse: ...


def cost_usd(model: str, usage: Usage) -> float:
    pin, pout = PRICES.get(model, (0.0, 0.0))
    return usage.input_tokens / 1e6 * pin + usage.output_tokens / 1e6 * pout
