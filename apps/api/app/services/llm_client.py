"""Bounded JSON-only LLM calls. The LLM never decides rules, math, offices or deadlines."""
from __future__ import annotations

import json
import time
from typing import Any, Optional

from .. import config


class LLMUnavailable(RuntimeError):
    pass


def _strict(schema: dict) -> dict:
    """OpenAI strict mode: every object lists all its properties as required and forbids extras; a property that
    was optional becomes nullable."""
    s = json.loads(json.dumps(schema))

    def walk(node):
        if not isinstance(node, dict):
            return
        if node.get("type") == "object" and "properties" in node:
            req = set(node.get("required", []))
            for k, v in node["properties"].items():
                walk(v)
                if k not in req and isinstance(v.get("type"), str):
                    v["type"] = [v["type"], "null"]
                    if "enum" in v:
                        v["enum"] = list(v["enum"]) + [None]
            node["required"] = list(node["properties"])
            node["additionalProperties"] = False
        if "items" in node:
            walk(node["items"])
    walk(s)
    return s


def _drop_nulls(obj):
    if isinstance(obj, dict):
        return {k: _drop_nulls(v) for k, v in obj.items() if v is not None}
    if isinstance(obj, list):
        return [_drop_nulls(v) for v in obj]
    return obj


class OpenAIClient:
    """Same contract as the Claude client: one bounded JSON-only call. Chat Completions + Structured Outputs."""

    provider = "openai"

    def __init__(self) -> None:
        import httpx
        self._http = httpx.Client(base_url=config.OPENAI_BASE_URL, timeout=45.0,
                                  headers={"Authorization": f"Bearer {config.OPENAI_API_KEY}"})

    available = True

    def _call(self, body: dict) -> dict:
        r = self._http.post("/chat/completions", json=body)
        if r.status_code >= 400:
            raise LLMUnavailable(f"openai {r.status_code}: {r.text[:300]}")
        return r.json()

    def json(self, system: str, user: Any, schema: Optional[dict] = None, max_tokens: int = 2000,
             images: Optional[list[dict]] = None) -> dict:
        content: list[dict] = [{"type": "image_url", "image_url": {
            "url": f"data:{img['media_type']};base64,{img['data']}"}} for img in images or []]
        content.append({"type": "text", "text": user if isinstance(user, str) else json.dumps(user, ensure_ascii=False)})
        sys_text = system + "\nRespond with a single JSON object only."
        body = {"model": config.OPENAI_MODEL, "max_completion_tokens": max(max_tokens, 1500),
                "messages": [{"role": "system", "content": sys_text}, {"role": "user", "content": content}]}
        t0 = time.time()
        if schema:
            try:
                resp = self._call({**body, "response_format": {"type": "json_schema", "json_schema": {
                    "name": "steno_output", "schema": _strict(schema), "strict": True}}})
            except LLMUnavailable:
                # schema not accepted in strict mode: plain JSON mode with the schema in the instructions
                body["messages"][0]["content"] = sys_text + "\nJSON schema to follow:\n" + json.dumps(schema)
                resp = self._call({**body, "response_format": {"type": "json_object"}})
        else:
            resp = self._call({**body, "response_format": {"type": "json_object"}})
        choice = resp["choices"][0]
        msg = choice.get("message", {})
        if msg.get("refusal") or choice.get("finish_reason") == "content_filter":
            raise LLMUnavailable("model declined")
        out = _drop_nulls(json.loads((msg.get("content") or "").strip()))
        out.setdefault("_latency_ms", int((time.time() - t0) * 1000))
        return out


class LLMClient:
    provider = "anthropic"

    def __init__(self) -> None:
        self._client = None
        if config.ANTHROPIC_API_KEY:
            import anthropic
            self._client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY, timeout=30.0, max_retries=1)

    @property
    def available(self) -> bool:
        return self._client is not None

    def json(self, system: str, user: Any, schema: Optional[dict] = None, max_tokens: int = 2000,
             images: Optional[list[dict]] = None) -> dict:
        if not self._client:
            raise LLMUnavailable("ANTHROPIC_API_KEY not set")
        content: list[dict] = []
        for img in images or []:
            content.append({"type": "image", "source": {"type": "base64", "media_type": img["media_type"],
                                                         "data": img["data"]}})
        content.append({"type": "text", "text": user if isinstance(user, str) else json.dumps(user, ensure_ascii=False)})
        output_config: dict = {"effort": config.LLM_EFFORT}
        if schema:
            output_config["format"] = {"type": "json_schema", "schema": schema}
        sys = system + "\nRespond with a single JSON object only."
        t0 = time.time()
        resp = self._client.messages.create(
            model=config.LLM_MODEL, max_tokens=max_tokens, system=sys,
            messages=[{"role": "user", "content": content}], output_config=output_config,
        )
        if resp.stop_reason == "refusal":
            raise LLMUnavailable("model declined")
        text = "".join(b.text for b in resp.content if b.type == "text").strip()
        if text.startswith("```"):
            text = text.strip("`").split("\n", 1)[1].rsplit("```", 1)[0]
        out = json.loads(text)
        out.setdefault("_latency_ms", int((time.time() - t0) * 1000))
        return out


_llm = None


def get_llm():
    global _llm
    if _llm is None:
        _llm = OpenAIClient() if config.llm_provider() == "openai" else LLMClient()
    return _llm
