# Project Status — Independent MIT v1.0

**Release date:** 2026-12-17
**Verification update:** 2026-12-18
**Version:** 1.0.0
**State:** Feature-complete for the v1.0 scope. The Docker Compose stack and the browser flows for student and admin are verified. RISC-V compilation and user-mode emulation are verified in an isolated test container. Physical RISC-V hardware and external AI provider mode are not verified.

Status words used in this document:
- **VERIFIED** — a command or browser test ran and passed on this machine.
- **PARTIALLY VERIFIED** — the behaviour was tested on one path only, or with a limit.
- **NOT VERIFIED** — no test was run.
- **BLOCKED** — a test was attempted or planned, but hardware, keys or tools are missing.

> Independent MIT is an independent educational platform. It is not an official MIT product and does not award MIT degrees or official MIT grades. All academic data shipped is draft material marked **UNVERIFIED — REQUIRES ACADEMIC REVIEW**.

## 1. What is complete

### Backend (Django 6 + DRF, 14 apps, migrations committed)
- `identity`: custom user, roles, profile, notifications, audit log, JWT auth (register/login/refresh/me), admin user management.
- `curriculum`: departments, programmes, versioned curricula, requirement groups and requirements, terms; `seed_academic` command (idempotent, `--reset-demo`).
- `catalog`: courses, versions, prerequisites, offerings, meetings, curriculum links, JSON catalogue import with validation.
- `degree_audit`: requirement evaluation engine, prerequisite integrity check, progress totals.
- `academic_planner`: multi-term plans, entries, prerequisite-order and unit validation, plan comparison.
- `class_planner`: timetables, entries (class/study), conflict detection, conflict-free schedule generation.
- `calendar`: unified event projection, personal events, ICS export and import with UID dedupe.
- `learning`: enrolments, workspace endpoint, modules, lectures, readings, activities with completion, resources, announcements.
- `assessment`: assessments, rubrics, submissions with files, automated test results, auto/AI/manual grading, late policies, timed exam sessions, finalization, reviews, revisions, my-grades.
- `ai_faculty`: six seeded agents, sessions/messages, knowledge sources, retrieval, offline knowledge-base answers with citations, optional OpenAI-compatible provider, discussion AI reply.
- `laboratories`: sandboxed runner (Docker or local rlimit subprocess), capabilities check, playground, exercises with tests, attempt history.
- `records`: academic records with origin, transcript JSON and PDF (reportlab), semester reports, learning outcomes, mastery records.
- `discussions`: threads, messages, accepted answers, AI reply, office-hour slots and bookings.
- `intelligence`: study sessions, analytics (study time, graded performance, mastery, weak topics, recommendations).
- Health endpoint `/api/health/`; whitenoise static serving for `DEBUG=false`.

### Frontend (React 19 + TypeScript + Vite 7, 28 pages, custom CSS design system)
- Login/register, Dashboard, all 12 applications with dedicated pages (Course Catalog, Course Detail, Degree Audit, Academic Planner, Class Planner, Academic Calendar, My Courses, Course Workspace, Lectures, Readings, Laboratory, Assignments, Assignment Detail, Examinations, Submissions, Grades, Grading Report, Feedback, AI Faculty, Discussions, Office Hours, Transcript, Analytics, Admin, Settings).
- JWT handling with refresh, role-aware navigation, notifications menu, light/dark theme, responsive layout.
- Typecheck passes; production build passes.

### Data
- `academic_data/courses/sample-catalog.json`: 4 departments, 14 subjects, 13 prerequisite edges, 4 terms, 8 offerings, 22 meetings.
- `academic_data/curricula/course-6-3.json`: programme 6-3, version `draft-2026`, 11 requirements across 6 groups (including labelled placeholders). GIR-HASS placeholder now requires 24 units in an institute list, so an empty plan shows 0/11 satisfied instead of 1/11.
- Demo accounts: `student` / `StudentPass123!`, `faculty` / `FacultyPass123!`, `admin` / `AdminPass123!`.

### Documentation and operations
- `README.md`, `QUICK_START.md`, `USER_GUIDE.md`, `ADMIN_GUIDE.md`, `LICENSE` (MIT + non-affiliation notice), `.env.example`, `.gitignore`, `.dockerignore`.
- `docs/`: PROJECT_OVERVIEW, SYSTEM_REQUIREMENTS, ACADEMIC_REQUIREMENTS, USER_ROLES_AND_PERMISSIONS, ACADEMIC_WORKFLOWS, TECHNOLOGY_DECISIONS, SYSTEM_ARCHITECTURE, DATABASE_DESIGN, API_DESIGN, SECURITY_ARCHITECTURE, AI_AGENT_ARCHITECTURE, DEPLOYMENT_ARCHITECTURE, DEVELOPMENT_ROADMAP, DATA_IMPORT_FORMAT, TEST_PLAN, PROJECT_STATUS.
- Scripts: `setup.sh`, `start.sh`, `stop.sh`, `backup.sh`, `restore.sh`, `package.sh`.
- Docker: `docker-compose.yml` (Postgres 17 + backend + nginx frontend), `infrastructure/docker/backend.Dockerfile`, `frontend.Dockerfile`, `nginx.conf`.
- Integration boundaries: `integrations/moodle/README.md`, `integrations/jupyter/README.md`, active `integrations/ai_providers/client.py`.

## 2. Verification performed on the build machine

### 2.1 Static checks and builds — VERIFIED

| Check | Result |
|-------|--------|
| `frontend npm run typecheck` (`tsc -b --noEmit`) | **Pass**, exit 0 |
| `frontend npm run build` (tsc + vite build) | **Pass**, exit 0; bundle ~444 kB JS / 128.86 kB gzip, ~29.92 kB CSS |
| `DJANGO_DEBUG=false manage.py check` (inside backend container) | **Pass**, "System check identified no issues" |
| `manage.py collectstatic` | 157 files copied; whitenoise configured |
| `manage.py seed_academic` (repeat run) | Idempotent; counts `courses: 0` on second run |
| Compose health | `db` healthy, `backend` healthy, `frontend` up |
| Health via nginx | `http://127.0.0.1:8080/api/health/` returned `{"status": "ok", "service": "independent-mit", "version": "1.0.0"}` |
| `/admin` via nginx | `http://127.0.0.1:8080/admin` returned 200 |

### 2.2 Automated backend tests — VERIFIED against PostgreSQL 17

Command:
`docker compose exec -T -e DJANGO_DEBUG=false backend python manage.py test tests --noinput -v 1`

Result: **Ran 29 tests in 45.607s — OK, exit 0**. Django created an isolated test database (`test_independent_mit`) and destroyed it after the run. The application database `independent_mit` and all app data were preserved. The same 29 tests also passed earlier on SQLite.

### 2.3 Docker Compose stack — VERIFIED (verified 2026-12-17, rechecked 2026-12-18)

| Check | Result |
|-------|--------|
| `docker compose up -d --build` | **Pass.** `independent-mit-backend`, `independent-mit-frontend` built; `postgres:17-alpine` pulled; volumes `imit_pgdata`, `imit_media` created |
| Database connectivity | **Pass.** Django reports `postgresql independent_mit db`; all migrations applied |
| Database seed | **Pass.** departments 4, courses 14, prerequisites 13, terms 4, offerings 8, meetings 22; accounts student, admin, faculty |
| Frontend served by nginx | **Pass.** `/`, `/catalog` (SPA fallback), `/admin` (SPA fallback), `/admin/login/` and static assets returned 200 |
| Frontend → backend through nginx | **Pass.** Login and live data endpoints returned 200 with PostgreSQL data |
| Existing data preserved | The local SQLite database, `.env`, media folder and existing Docker containers/volumes were not deleted. |

Changes made for the Compose stack:
- `docker-compose.yml`: the backend container always uses PostgreSQL and `DJANGO_DEBUG=false`, even when the local `.env` has SQLite settings. `LAB_USE_DOCKER` is fixed to `false` in the container.
- `infrastructure/docker/backend.Dockerfile`: added `curl gcc g++ libc6-dev`, so the container can run C and C++ labs with the local runner and report toolchain status.

### 2.4 C/C++ Docker sandbox on the host — VERIFIED (17/17 checks)

The compose backend container has no Docker socket, so it uses the `local-rlimit` runner for labs. The Docker sandbox branch was tested against the code on the host with `LAB_USE_DOCKER=true`. Log: `/tmp/imit-shots/sandbox-test.log`. Test script: `/tmp/imit-pw/sandbox_test.py` (temporary, outside the release).

| Check | Result |
|-------|--------|
| Docker backend selected | **Pass** (`docker_available: true`) |
| C compile + run, stdin/stdout | **Pass**, output `60`, exit 0, backend `docker` |
| C++ compile + run, stdin/stdout | **Pass**, output `1 9 17`, exit 0, backend `docker` |
| C compilation error diagnostics | **Pass**, gcc diagnostic returned, stage `compile`, exit 1 |
| C runtime error (segfault) | **Pass**, exit 139, `ok: false` |
| C timeout enforced | **Pass**, killed, `timed_out: true`, `exit_code: -9` |
| Memory limit (64 MB limit, program requests 200 MB) | **Pass**, exit 137, `ok: false` |
| File permissions | **Pass**, source mode `0644`, directory mode `0755` |
| Host files outside sandbox not readable | **Pass**, `.env` and `~/.ssh` gave `FileNotFoundError` |
| PID namespace isolation | **Pass**, PID 1 was the sandbox process, not host init |
| Workdir read-only, `/tmp` tmpfs writable | **Pass** |
| Root filesystem read-only | **Pass**, writes to `/`, `/usr`, `/etc/passwd` failed |
| Network disabled | **Pass**, connection to `1.1.1.1:80` failed |
| Docker compile timeout cleanup | **Pass**, timed out, no leftover container |
| Process (pids) limit | **Pass**, forked 63 processes then stopped |
| Temporary directories cleaned | **Pass**, no `/tmp/imit-lab-*` left |
| No leftover sandbox containers | **Pass** (user's own `heuristic_kilby` hello-world container ignored) |

What this proves: compilation and runtime limits work in Docker for C and C++. What it does not prove: strong isolation from the host. The sandbox security boundary still needs the hardening checklist in `SECURITY_ARCHITECTURE.md` before any shared or public deployment.

### 2.5 Browser testing with Playwright — VERIFIED

Tool: Playwright 1.66.0, Chromium headless, against `http://127.0.0.1:8080` (nginx + production build + PostgreSQL backend). Logs and screenshots are in `/tmp/imit-shots/` (temporary, outside the release).

**Student flow — 21/21 checks passed, exit 0, no console errors, no page errors, no failed API requests.**
Log: `/tmp/imit-shots/student-e2e.log`, results: `/tmp/imit-shots/student-e2e-results.json`.
Covered: login and dashboard; degree audit; catalog search, tabs, course registration and workspace; learning pages; assignment submission; grading report, grades, submissions and feedback; examinations form; academic planner; class planner; calendar and ICS; AI Faculty; discussions (create thread, AI reply, accept answer, delete thread); office hours (book and cancel); laboratories (Python, C, playground); transcript, report and PDF; analytics; settings and theme; `/admin` access denied for a student; mobile 390px layout and navigation menu; sign out.

**Admin flow — 12/12 checks passed, exit 0, no console errors, no page errors, no failed API requests.**
Log: `/tmp/imit-shots/admin-e2e.log`, results: `/tmp/imit-shots/admin-e2e-results.json`.
Covered: admin login and dashboard; direct `/admin` URL and overview; Users & roles tab and save roles; audit log; create and publish assessment (deleted after test through the API); create knowledge source (deleted after test through the API); catalog compare courses modal and catalogue import modal; responsive mobile admin layout; sign out.

Test data: browser tests created one student enrollment, one assignment submission, one transcript report and one lab submission. The test assessments, knowledge sources, discussion threads and office-hour booking were removed after the tests. No production data was deleted.

### 2.6 RISC-V verification — PARTIALLY VERIFIED

The backend source defines the RISC-V lab as `main.s`, Docker image `riscv64/ubuntu:24.04`, compile with `riscv64-linux-gnu-gcc -static -o main main.s`, run with `qemu-riscv64 ./main`. This is RV64 GNU/Linux user-mode execution under QEMU, not bare-metal hardware.

Verified in an isolated `gcc:14` Docker container with the cross-toolchain and QEMU installed only inside the container (host packages not changed). Log: `/tmp/imit-shots/riscv-test.log`.

| Check | Result |
|-------|--------|
| Toolchain in test container | **Pass**: `riscv64-linux-gnu-gcc 14.2.0`, `qemu-riscv64 10.0.13` |
| Assembly compile and run (17 + 25) | **Pass**: ELF64 RISC-V, static GNU/Linux; objdump showed `li a0,17; addi a0,a0,25; li a7,93; ecall`; QEMU exit code 42 |
| C program compile and run with stdin | **Pass**: returned `60` and `7`, exit 0 |
| Compile error | **Pass**: gcc diagnostic returned, exit 1 |
| Hello world | **Pass**: printed output, exit 0 |
| Invalid instruction (`.word 0xffffffff`) | **Pass**: SIGILL, exit 132 |

App path on the host: the host does not have `riscv64-linux-gnu-gcc` or `qemu-riscv64`. The app reports this correctly:
- `GET /api/lab/capabilities/` returned `{"languages":{"python":true,"c":true,"cpp":true,"riscv":false},"riscv_simulator":false,"docker_backend":false,"execution_backend":"local-rlimit", ...}`.
- `POST /api/lab-exercises/4/run/` and `POST /api/lab/run/` for RISC-V returned the clear error "The riscv toolchain is not installed on this machine...".

So the in-app RISC-V execution path is **NOT VERIFIED** on the host (toolchain not installed), and the compile/emulation behaviour is **VERIFIED** in the test container.

Physical ESP32-C3 (RV32 bare-metal) target: **BLOCKED**. No board, debugger or ESP-IDF RISC-V toolchain is available on this machine. The seed exercise notes that simulation is used when no physical board/toolchain exists.

### 2.7 Commands altered or bugs fixed during verification

Real bugs found by the browser tests and fixed in source, then rebuilt and retested:
- `infrastructure/docker/backend.Dockerfile`: added `gcc g++ libc6-dev curl` for C/C++ lab capability in the container.
- `infrastructure/docker/nginx.conf`: added `location = /admin` SPA fallback so the React admin page loads on a direct URL.
- `backend/apps/laboratories/services.py`: make lab source and temp directory world-readable for the Docker runner; name run/compile containers `imit-lab-run-*` / `imit-lab-compile-*` and force cleanup on timeout.
- `backend/apps/assessment/views.py`: assessment creation notified with an enrolment id instead of a `User` object, giving HTTP 500 when a student was enrolled. It now notifies the actual users.
- `backend/apps/discussions/views.py`: added nested `messages` to the thread serializer; duplicate office-hour booking now returns HTTP 400 with a clear message instead of HTTP 500.
- `frontend/src/applications/Catalog.tsx`: course compare sent course ids instead of course codes; the comparison modal was empty. It now sends codes.
- `frontend/src/applications/CourseDetail.tsx`: offerings filter compared the wrong term fields and showed no offerings. Fixed.
- `frontend/src/applications/Discussions.tsx`: deleted thread detail stayed visible. Fixed.
- `frontend/src/applications/OfficeHours.tsx`: next slot date was computed in local time instead of UTC. Fixed so booking sends 16:00Z correctly.
- `frontend/src/applications/Transcript.tsx`: paginated reports response crashed the page. Fixed with `results()`.

Operational note: after rebuilding only the backend container, nginx can return 502 until the frontend container is restarted (new backend IP). Restart the frontend after the backend.

## 3. Remaining not verified / blocked items

| Item | Status | Reason | What the user should check |
|------|--------|--------|----------------------------|
| Physical ESP32-C3 RISC-V hardware / bare-metal | **BLOCKED** | No board or ESP-IDF toolchain on this machine | Connect a board, install the ESP-IDF RISC-V toolchain, flash and run the bare-metal exercise |
| RISC-V lab execution in the app on the host | **NOT VERIFIED** | Host lacks `riscv64-linux-gnu-gcc` and `qemu-riscv64`; Docker image `riscv64/ubuntu:24.04` not pulled | Install the toolchain and QEMU on the host, or run the backend with Docker enabled |
| Docker sandbox for C/C++ inside the Compose stack | **PARTIALLY VERIFIED** | Tested on the host backend with `LAB_USE_DOCKER=true`; the Compose backend has no Docker socket and uses `local-rlimit` | Run the stack on a host that gives the backend a Docker socket, or test on the host backend |
| External AI provider mode (OpenAI-compatible) | **NOT VERIFIED** | No API key configured | Set `AI_PROVIDER=openai_compatible` and the key, ask an agent, confirm mode and citations |
| RISC-V Docker image path (`riscv64/ubuntu:24.04`) | **PARTIALLY VERIFIED** | Emulation verified in an isolated `gcc:14` container, not through the app's configured image | Pull `riscv64/ubuntu:24.04` and run the lab through the app |
| `start.sh` / `stop.sh` / `backup.sh` / `restore.sh` full runs | **NOT VERIFIED** | The Compose stack was started with Docker directly; scripts inspected but not run end to end | Run `bash infrastructure/scripts/setup.sh` and `start.sh` on a clean checkout; run a backup and restore |
| Frontend served by nginx vs dev server | **VERIFIED** (nginx production build used for all Playwright tests) | — | — |
| Other browsers | **NOT VERIFIED** | Playwright tested Chromium only | Open the app in Firefox and Safari |

## 4. Known limitations

- Local subprocess sandbox is not a strong isolation boundary (documented in `SECURITY_ARCHITECTURE.md`); use Docker for untrusted code.
- The backend Compose container runs labs with the local subprocess runner (`LAB_USE_DOCKER=false`) because it has no Docker socket. The Docker sandbox is available when the backend runs on the host with Docker installed.
- JWT tokens in `localStorage`; no MFA; no login-specific rate limit beyond global throttling. Not production-hardened without the checklist in `SECURITY_ARCHITECTURE.md`.
- Django development server is used for the local stack and inside the backend container; production needs gunicorn/uwsgi + HTTPS.
- Offline AI mode retrieves and composes from knowledge sources; it is not a general-purpose conversational model and says so.
- Written-work AI grading requires a configured provider; without it, manual grading is used.
- Moodle and Jupyter are integration boundaries only (no active sync).
- Search is simple text filtering; no full-text index.
- Single curriculum version per student is audited (the active version); multiple programmes are data-driven but only one sample programme ships.
- No email delivery; notifications are in-app.

## 5. Data status

- All catalogue/curriculum entries: `UNVERIFIED — REQUIRES ACADEMIC REVIEW`.
- No official MIT text, logo or data is included; subjects and requirements are original drafts.
- Demo course content (lectures, readings, assessments, lab exercises, knowledge sources) is illustrative sample content created for the seed command.

## 6. Next steps (see `DEVELOPMENT_ROADMAP.md`)

1. Academic review and verification of `academic_data/` entries; fill placeholders.
2. Add automated browser tests for other browsers and run them in CI.
3. Verify external AI provider mode with a real key.
4. Test the RISC-V lab in the app with the toolchain installed and the configured Docker image.
5. Test physical ESP32-C3 hardware.
6. Complete the security hardening checklist before any shared/public deployment.

## 7. File inventory (top level)

```
independent-mit/
├── README.md, QUICK_START.md, USER_GUIDE.md, ADMIN_GUIDE.md, LICENSE
├── .env.example, .gitignore, .dockerignore, docker-compose.yml
├── academic_data/ (README, courses/sample-catalog.json, curricula/course-6-3.json)
├── backend/ (manage.py, requirements.txt, config/, apps/ ×14, tests/, migrations)
├── frontend/ (package.json, package-lock.json, vite.config.ts, tsconfig.json, index.html, src/)
├── infrastructure/ (docker/, scripts/ ×6, backups/README.md)
├── integrations/ (README.md, ai_providers/client.py, moodle/README.md, jupyter/README.md)
└── docs/ (16 documents listed above)
```
