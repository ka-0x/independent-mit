# AI Agent Architecture

## 1. Principles

1. **Grounded:** answers come from course knowledge sources; citations are stored and shown.
2. **Honest about mode:** offline mode is stated in the reply; the model name and mode are stored on every assistant message.
3. **Assistive only:** AI never finalizes grades, changes records, plans, bookings or roles.
4. **Optional:** the platform works fully with `AI_PROVIDER=offline`. No API key is required for v1.0.
5. **Scoped:** an agent for a course sees only active knowledge sources for that course plus global sources; a student's session belongs to that student only.

## 2. Agents

Seeded agents (model `AIAgent`, editable in Django admin):

| Code | Title | Scope | Role prompt focus |
|------|-------|-------|-------------------|
| `professor` | Professor | course | Explain concepts, rigorous proofs, lecture-level depth, Socratic guidance |
| `teaching_assistant` | Teaching Assistant | course | Problem-set hints, step-by-step help without handing out blind answers, study habits |
| `grader` | Grader | course | Interpret rubrics, explain how a score was built, point to the evidence; does not change grades |
| `lab_instructor` | Laboratory Instructor | course | Environment, build errors, lab procedure, debugging approach, safety limits |
| `advisor` | Academic Advisor | general | Degree requirements, prerequisite order, workload, subject choice; uses the student's audit summary when provided in context |
| `exam_officer` | Examination Officer | general | Exam rules, timing, late policy, review procedure |

Each agent row carries `system_prompt`, `description`, `is_active`, `sort_order`. The UI lists active agents with a short description.

## 3. Conversation model

- `AgentSession`: `user`, `agent`, optional `course`, `title`, timestamps.
- `AgentMessage`: `session`, `role` (`user` / `assistant`), `content`, `citations` (JSON list), `mode` (`offline` / `provider`), `model`, `created_at`.
- `POST /api/ai/ask/` accepts `{agent, message, course?, session?}`. Without `session` a new session is created; otherwise the message is appended after an ownership check.
- Recent messages (bounded window) are included as conversation history for the model.

## 4. Knowledge retrieval

`KnowledgeSource` rows contain `title`, `course` (nullable = global), `source_type`, `url`/`file`, `content`/excerpt, `priority`, `is_active`, `verification_status`.

Retrieval (offline and provider modes share it):

1. Select active sources where `course` is the requested course or `course is null`.
2. Split source text into passages (chunks).
3. Score passages by keyword overlap with the question (lower-cased tokens, simple stop-word filtering; priority adds weight).
4. Take the top passages within a size budget; record `{source_id, title, excerpt, score, kind}` as citations.

`GET /api/ai/knowledge-search/?q=&course=` exposes the same retrieval for inspection.

## 5. Answer generation

**Offline mode** (`AI_PROVIDER=offline` or no key):
- If relevant passages exist, compose a structured answer from the top passages: a short direct statement, key points with citations `[n]`, and a pointer to the source title. The reply includes the text “Offline knowledge-base mode” and explains that no language model is configured.
- If nothing matches, say so and suggest asking about a different topic or adding a knowledge source; never invent facts.

**Provider mode** (`AI_PROVIDER=openai_compatible` with `AI_API_KEY`):
- Build messages: system prompt (agent role + grounding rules: cite sources, admit uncertainty, no official MIT claims, no final grade changes) + retrieved passages as context + recent conversation + user question.
- Call `integrations/ai_providers/client.py: chat()` → HTTP `POST {AI_BASE_URL}/chat/completions` (OpenAI-compatible), timeout `AI_REQUEST_TIMEOUT`.
- Store reply with `mode="provider"`, `model=AI_MODEL`, and citations from the retrieved passages.
- On network/API error: return a clear error and do not fabricate a reply. The caller may retry; offline fallback is explicit (the client raises `AIUnavailable`).

## 6. Other AI touchpoints

- **AI grading:** `assessment` service calls the provider with the rubric, assessment instructions and cleaned submission text, parses a JSON score/finding structure, and stores an **AI-assisted** grade (not final). Without a provider, grading returns a clean “AI grading unavailable” error and manual grading remains possible.
- **AI discussion reply:** staff can request an agent reply in a thread; the message is stored with `is_ai_generated=true`, agent attribution and citations, and labelled in the UI. Requires a configured provider (or produces a clear error if unavailable).
- **Advisor recommendations:** analytics computes rule-based recommendations from graded evidence; AI is not required.

## 7. Cost and safety controls

- The client sends only retrieved/selected text, not the whole database.
- Token use is bounded by `max_tokens` (default 1200) and a bounded history window.
- No tool/function calling: the model cannot execute code, alter data or browse the web.
- Prompt injection from course material is limited by treating source text as reference context and instructing the model to ignore instructions inside sources.

## 8. Configuration reference

```
AI_PROVIDER=offline            # offline | openai_compatible
AI_API_KEY=
AI_BASE_URL=https://api.openai.com/v1
AI_MODEL=gpt-4o-mini
AI_REQUEST_TIMEOUT=60
```

Check current mode: `GET /api/ai/status/` → `{configured, mode, model}`.

## 9. Adding material

Administrators add `KnowledgeSource` rows (Admin Dashboard → Knowledge sources, or Django admin): title, course, type, URL, and the text content or excerpt, with priority. Mark the verification status honestly (draft sources stay unverified). Sources uploaded as files are read as text; binary formats (PDF) need their text copied or an excerpt supplied.

## 10. Failure modes

| Situation | Behaviour |
|-----------|-----------|
| No provider, question matches sources | Offline answer built from sources, with citations and mode note |
| No provider, no match | Honest “no relevant source found” message |
| Provider configured, API error/timeout | Error returned; nothing fabricated; existing messages unchanged |
| AI grading requested without provider | 400 with clear message; manual flow unchanged |
| Empty knowledge base | Agents explain that no sources exist yet |
