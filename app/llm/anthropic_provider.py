"""Claude through the official Anthropic Python SDK.

Needs an API key: put ANTHROPIC_API_KEY=... in your .env file (never commit it).
"""

from __future__ import annotations

from typing import Any

import anthropic

from app.llm.base import LLMResponse, ToolCall, Usage


class AnthropicProvider:
    def __init__(self, model: str = "claude-opus-5-5", effort: str = "medium", client: Any = None):
        self.model = model
        self.effort = effort
        self.client = client or anthropic.Anthropic()

    @staticmethod
    def _tools(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
        out = []
        for t in tools:
            schema = dict(t["parameters"])
            schema.setdefault("additionalProperties", False)
            out.append({"name": t["name"], "description": t["description"], "input_schema": schema, "strict": True})
        return out

    @staticmethod
    def _to_anthropic(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for m in messages:
            if m["role"] == "assistant":
                # Send Claude's own content blocks back unchanged (keeps thinking blocks valid).
                content = m.get("raw")
                if content is None:
                    content = [{"type": "text", "text": m.get("content") or ""}]
                    content += [{"type": "tool_use", "id": tc.id, "name": tc.name, "input": tc.args}
                                for tc in m.get("tool_calls") or []]
                out.append({"role": "assistant", "content": content})
            elif m["role"] == "tool":
                block = {"type": "tool_result", "tool_use_id": m["tool_call_id"], "content": m["content"]}
                if m.get("is_error"):
                    block["is_error"] = True
                # All tool results for one assistant turn go in ONE user message.
                if out and out[-1]["role"] == "user" and isinstance(out[-1]["content"], list) \
                        and out[-1]["content"] and out[-1]["content"][0].get("type") == "tool_result":
                    out[-1]["content"].append(block)
                else:
                    out.append({"role": "user", "content": [block]})
            else:
                out.append({"role": "user", "content": m["content"]})
        return out

    def chat(self, system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None
             ) -> LLMResponse:
        kwargs: dict[str, Any] = {}
        if tools:
            kwargs["tools"] = self._tools(tools)
        r = self.client.beta.messages.create(
            model=self.model,
            max_tokens=16000,
            system=system,
            messages=self._to_anthropic(messages),
            output_config={"effort": self.effort},
            # If a safety classifier declines, let the API retry on a fallback model automatically.
            betas=["server-side-fallback-2026-07-01"],
            extra_body={"fallbacks": "default"},
            **kwargs,
        )
        if r.stop_reason == "refusal":
            return LLMResponse(text="Sorry, I can't help with that request.", stop_reason="refusal",
                               raw=r.content, usage=Usage(r.usage.input_tokens, r.usage.output_tokens))
        text = "".join(b.text for b in r.content if b.type == "text")
        calls = [ToolCall(id=b.id, name=b.name, args=dict(b.input)) for b in r.content if b.type == "tool_use"]
        return LLMResponse(text=text, tool_calls=calls, stop_reason=r.stop_reason, raw=r.content,
                           usage=Usage(r.usage.input_tokens, r.usage.output_tokens))
