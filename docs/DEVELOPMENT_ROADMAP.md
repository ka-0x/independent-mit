# Development Roadmap

Status of v1.0 is in `PROJECT_STATUS.md`. This roadmap lists work after v1.0 in priority order. Items are proposals, not promises.

## Phase 1 — Verification and hardening (next)

1. **Run the Docker Compose stack** on a machine with Docker; fix any issues found; add a `gunicorn` service for the backend and an HTTPS reverse proxy example.
2. **Academic review of draft data:** check every subject and requirement in `academic_data/` against official sources; record `source_reference` and set `verified: true`; complete the `GIR-HASS` placeholder with a reviewed subject list.
3. **Security hardening for shared use:** login rate limiting/lockout, optional HTTP-only cookie tokens, registration toggle, email verification.
4. **Browser smoke tests** (Playwright) for login, registration, submit, grade review and lab run.

## Phase 2 — Learning experience

5. **Rich content authoring:** markdown editor with preview for lectures and announcements; PDF slide viewer; embedded video support.
6. **Notifications and email:** optional SMTP delivery for deadlines and grade releases.
7. **Gradebook view:** term-by-term grade table for students and staff with export.
8. **Planner improvements:** drag-and-drop plan editing; suggested plans from audit gaps; degree-audit “what-if” mode.
9. **Study timer:** start/stop timer that writes `StudySession` directly.

## Phase 3 — Assessment depth

10. **Code test harness for multiple files** and per-language templates in the sandbox.
11. **AI grading calibration:** store model/version/confidence, require human review threshold, batch grading queue with filters.
12. **Plagiarism/similarity hints** (local diff against previous cohorts) — advisory only.
13. **Rubrics library** reusable across assessments.

## Phase 4 — Integrations

14. **Moodle connector (read-only first):** course content and deadlines import with source references; see `integrations/moodle/README.md`.
15. **Calendar subscriptions:** authenticated ICS URL per user for live sync.
16. **Jupyter notebook viewing** (read-only uploaded notebooks) and JupyterHub boundary as described in `integrations/jupyter/README.md`.
17. **GitHub classroom-style repository submissions** (repo URL + commit SHA stored with the submission).

## Phase 5 — Scale and operations

18. **PostgreSQL in CI** matrix with SQLite; migrations verified on both.
19. **Observability:** structured request logs, health details, error reporting hooks.
20. **Backup automation:** scheduled backups, retention policy, restore drill script.
21. **Multi-language interface** (accessibility and translation infrastructure).

## Done in v1.0 (for reference)

- All twelve applications with backend, API, migrations and React pages.
- 29 acceptance tests across all applications; passing.
- Offline AI knowledge-base mode with citations; optional OpenAI-compatible provider.
- Laboratory sandbox: Docker or rlimit subprocess; Python, C, C++, RISC-V simulation detection.
- Grade workflow: auto/AI/manual → finalize → review → revision history.
- Transcript JSON/PDF, semester reports, mastery, analytics.
- Docs, scripts (setup, start, stop, backup, restore, package), Docker files, `.env.example`, licence with MIT notice.
