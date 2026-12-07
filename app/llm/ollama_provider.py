"""Free, local LLMs through Ollama (runs on your own GPU)."""

from __future__ import annotations

import json
import os
import uuid
from typing import Any

import ollama

from app.llm.base import LLMResponse, ToolCall, Usage


class OllamaProvider:
    def __init__(self, model: str, host: str = "http://127.0.0.1:11434", num_ctx: int | None = None):
        self.model = model
        self.client = ollama.Client(host=host)
        self.options = {"temperature": 0, "num_ctx": num_ctx or int(os.getenv("OLLAMA_NUM_CTX", "12288"))}
        think = os.getenv("OLLAMA_THINK")  # some models support thinking; off by default for speed
        self.think = None if think is None else think.lower() == "true"

    def _to_ollama(self, system: str, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = [{"role": "system", "content": system}]
        for m in messages:
            if m["role"] == "assistant":
                msg: dict[str, Any] = {"role": "assistant", "content": m.get("content") or ""}
                if m.get("tool_calls"):
                    msg["tool_calls"] = [{"function": {"name": tc.name, "arguments": tc.args}}
                                         for tc in m["tool_calls"]]
                out.append(msg)
            elif m["role"] == "tool":
                out.append({"role": "tool", "content": m["content"], "tool_name": m["name"]})
            else:
                out.append({"role": m["role"], "content": m["content"]})
        return out

    def chat(self, system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None
             ) -> LLMResponse:
        kwargs: dict[str, Any] = {}
        if tools:
            kwargs["tools"] = [{"type": "function", "function": t} for t in tools]
        if self.think is not None:
            kwargs["think"] = self.think
        r = self.client.chat(model=self.model, messages=self._to_ollama(system, messages),
                             options=self.options, **kwargs)
        calls = []
        for tc in r.message.tool_calls or []:
            args = tc.function.arguments
            if isinstance(args, str):  # some models return a JSON string
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {"_raw": args}
            calls.append(ToolCall(id=uuid.uuid4().hex[:12], name=tc.function.name, args=dict(args or {})))
        return LLMResponse(
            text=r.message.content or "",
            tool_calls=calls,
            usage=Usage(r.prompt_eval_count or 0, r.eval_count or 0),
            stop_reason="tool_use" if calls else "end_turn",
        )
