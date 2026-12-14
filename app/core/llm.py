"""Tiny LLM client: Ollama by default, OpenAI when a key is set.

The LLM only writes narrative text. Detection, correlation and SQL are
deterministic, so the platform still works (with template text) when no model
is reachable.
"""
import logging

import httpx

from app.core.config import get_settings

log = logging.getLogger(__name__)

# Runtime overrides set from the Settings page. The OpenAI key stays in memory only.
runtime: dict[str, str] = {}


def current() -> dict[str, str]:
    s = get_settings()
    provider = runtime.get("provider", s.llm_provider)
    key = runtime.get("openai_api_key", s.openai_api_key)
    model = runtime.get("model") or (s.openai_model if provider == "openai" else s.ollama_model)
    return {"provider": provider, "model": model, "has_openai_key": bool(key)}


def complete(system: str, prompt: str) -> str | None:
    """Return the model's reply, or None when no model is reachable."""
    s, cfg = get_settings(), current()
    messages = [{"role": "system", "content": system}, {"role": "user", "content": prompt}]
    try:
        if cfg["provider"] == "openai":
            key = runtime.get("openai_api_key", s.openai_api_key)
            if not key:
                return None
            r = httpx.post("https://api.openai.com/v1/chat/completions", timeout=s.llm_timeout_s,
                           headers={"Authorization": f"Bearer {key}"},
                           json={"model": cfg["model"], "messages": messages, "temperature": 0.2})
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"].strip()
        r = httpx.post(f"{s.ollama_url}/api/chat", timeout=s.llm_timeout_s,
                       json={"model": cfg["model"], "messages": messages, "stream": False,
                             "options": {"temperature": 0.2}})
        r.raise_for_status()
        return r.json()["message"]["content"].strip()
    except Exception as exc:  # noqa: BLE001 - any failure means "fall back to template"
        log.warning("LLM unavailable (%s): %s", cfg["provider"], exc)
        return None
