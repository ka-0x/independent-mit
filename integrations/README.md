# Integrations

| Path | Status in v1.0 | Purpose |
|------|----------------|---------|
| `ai_providers/client.py` | **Active** | OpenAI-compatible chat-completions client plus `provider_status()`. Used by the AI Faculty app. Offline mode when no provider/key is configured. |
| `moodle/README.md` | Boundary only | Intended Moodle content/deadline sync; reserved `MOODLE_*` env variables. No active code. |
| `jupyter/README.md` | Boundary only | Intended notebook integration boundaries; no active code. |

The backend adds the project root to `sys.path` in `config/settings.py`, so `integrations.ai_providers.client` imports directly.

## AI provider quick reference

```python
from integrations.ai_providers import client as ai_client

status = ai_client.provider_status()          # {'configured': bool, 'mode': 'offline'|'external', 'model': ...}
reply = ai_client.chat([{"role": "user", "content": "..."}])  # raises AIUnavailable if offline or on error
```

Provider selection uses `.env`: `AI_PROVIDER=offline|openai_compatible`, `AI_API_KEY`, `AI_BASE_URL`, `AI_MODEL`, `AI_REQUEST_TIMEOUT`. See `docs/AI_AGENT_ARCHITECTURE.md`.
