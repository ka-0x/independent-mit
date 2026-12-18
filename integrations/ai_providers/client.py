"""Pluggable AI model client (OpenAI-compatible HTTP API).

Configuration comes from environment variables only:
  AI_PROVIDER=offline | openai_compatible
  AI_API_KEY=...      (never hard-coded, never committed)
  AI_BASE_URL=https://api.openai.com/v1   (works with OpenAI, OpenRouter, Groq, Ollama, LM Studio…)
  AI_MODEL=gpt-4o-mini

If no provider is configured the platform stays fully usable: every non-AI
feature works and AI faculty agents fall back to an offline knowledge-base
mode that cites course sources.
"""
import json
import urllib.error
import urllib.request

from django.conf import settings


def provider_status():
    configured = settings.AI_PROVIDER != "offline" and bool(settings.AI_API_KEY)
    if settings.AI_PROVIDER == "offline":
        configured = False
    return {
        "provider": settings.AI_PROVIDER,
        "model": settings.AI_MODEL if configured else None,
        "configured": configured,
        "mode": "external" if configured else "offline",
        "base_url": settings.AI_BASE_URL if configured else None,
    }


class AIUnavailable(Exception):
    pass


def chat(messages, temperature=0.2, max_tokens=1200, timeout=None):
    """Call the configured chat-completions endpoint. Raises AIUnavailable when not configured or on error."""
    if not provider_status()["configured"]:
        raise AIUnavailable("No AI model provider is configured. Set AI_PROVIDER, AI_API_KEY, AI_BASE_URL and AI_MODEL in .env to enable external models.")
    url = settings.AI_BASE_URL.rstrip("/") + "/chat/completions"
    payload = json.dumps({
        "model": settings.AI_MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }).encode("utf-8")
    req = urllib.request.Request(url, data=payload, method="POST", headers={
        "Content-Type": "application/json",
        "Authorization": f"Bearer {settings.AI_API_KEY}",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout or settings.AI_REQUEST_TIMEOUT) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return {
            "text": data["choices"][0]["message"]["content"],
            "model": settings.AI_MODEL,
            "provider": settings.AI_PROVIDER,
        }
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        raise AIUnavailable(f"AI provider returned HTTP {exc.code}: {detail}")
    except Exception as exc:  # network, timeout, bad JSON
        raise AIUnavailable(f"AI provider request failed: {exc}")
