"""Optional OpenAI-compatible LLM endpoint.

Point JARVIS_LLM_BASE_URL at a local runtime (Ollama, LM Studio, llama.cpp's
server) or a hosted API. When unset, the assistant falls back to formatted
search results without an LLM summary."""

from __future__ import annotations

import json
import os
import urllib.request

DEFAULT_MODEL = "qwen3:8b"


def endpoint_config() -> tuple[str, str, str | None]:
    base = os.environ.get("JARVIS_LLM_BASE_URL", "").rstrip("/")
    model = os.environ.get("JARVIS_LLM_MODEL", DEFAULT_MODEL)
    key = os.environ.get("JARVIS_LLM_API_KEY") or None
    return base, model, key


def available() -> bool:
    return bool(endpoint_config()[0])


def chat(system: str, user: str, max_tokens: int = 512, timeout: int = 90) -> str | None:
    """Return the model's reply, or None when no endpoint is configured."""
    base, model, key = endpoint_config()
    if not base:
        return None
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": 0.2,
        "max_tokens": max_tokens,
    }
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    request = urllib.request.Request(
        base + "/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        data = json.loads(response.read().decode("utf-8"))
    return data["choices"][0]["message"]["content"].strip()
