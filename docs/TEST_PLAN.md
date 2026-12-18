# Test Plan and Coverage Map

## 1. How to run

```bash
# Backend acceptance tests (about 45 seconds)
cd backend && .venv/bin/python manage.py test tests

# Frontend typecheck and production build
cd frontend && npm run typecheck && npm run build

# Manual smoke test (preview)
bash infrastructure/scripts/start.sh   # then open http://127.0.0.1:5173 and sign in as student
```

## 2. Backend test suite (`backend/tests/test_workflows.py`, 29 tests)

| Area | What is verified |
|------|------------------|
| Authentication and roles | Register, login, `/api/auth/me/`; student is refused at admin endpoints; staff role checks; password validation |
| Catalogue import | Valid import creates courses; verified entry without `source_reference` is rejected with a clear error |
| Degree audit | Requirement evaluation from records, earned units, outstanding courses, placeholder labels, transfer origin |
| Academic planner | Prerequisite order violations detected; valid plan passes; unit totals |
| Class planner | Timetable conflict detection; conflict-free schedule generation; study sessions ignored for conflicts |
| Calendar | Unified events (classes, deadlines, exams), personal event CRUD, ICS export, ICS import dedupe |
| Learning (LMS) | Workspace content for enrolled student, staff content creation, upload limits and extension checks, activity completion |
| Assessment and grading | Programming submission → sandbox tests → auto grade → finalize; finalized grade cannot be silently overwritten; review accepted → revision created keeping old grade; manual grading; late policy and penalty; timed exam start/limit; grades list |
| AI Faculty | Offline answers include “Offline knowledge-base mode” and citations; knowledge search; sessions owned by user; AI unavailable errors are clean |
| Discussions | Thread, reply, accept answer, staff AI reply marked as AI |
| Office hours | Slot creation, booking, duplicate/capacity rules, cancel, calendar entry |
| Laboratory | Python exercise passes tests; C and C++ compile and run (when compilers exist); RISC-V reports unavailable honestly; playground timeout is enforced |
| Records | Transcript JSON and PDF; semester report generation; learning outcomes; mastery from graded evidence |
| Intelligence | Analytics endpoint: study time, course performance from graded assessments, mastery and weak topics |

Tests use Django's test database and `APIClient`; they seed their own data and do not touch the development database.

## 3. Frontend checks

- `npm run typecheck` — TypeScript strict build check across all pages and components (passes).
- `npm run build` — production Vite bundle (passes; about 444 kB JS, 30 kB CSS before gzip).
- Manual preview check during release: login as `student` loaded the dashboard with live API data (my-courses, degree-audit, calendar events, analytics, notifications all returned 200; no console errors).

## 4. Not covered / not run in this release

| Item | Reason | Mitigation |
|------|--------|------------|
| Docker Compose stack | Verified on Ubuntu 26.04 on 2026-12-17: build, healthy containers, PostgreSQL data, nginx proxy, login and API calls | Rerun on a clean checkout for release changes; see `PROJECT_STATUS.md` |
| Docker sandbox runner | Verified for Python on the host with `LAB_USE_DOCKER=true`; C/C++ image `gcc:14` not pulled | Pull `gcc:14` and run a C/C++ lab; compose sets `LAB_USE_DOCKER=false` |
| RISC-V lab execution | No RISC-V toolchain on build machine | Unavailable path tested; compiler/qemu commands reviewed |
| External AI provider calls | No API key on build machine | Offline mode tested; client code reviewed; errors handled cleanly |
| Browser end-to-end automation | No Playwright suite in v1.0 | Manual preview smoke; roadmap item for Phase 1 |
| PostgreSQL automated tests | Compose stack used PostgreSQL 17 successfully; the 29 tests ran on SQLite | Run tests with `DATABASE_URL=postgres://...` in CI |
| Load/performance testing | Not a target for local-first use | Pagination, indexes on keys, simple queries |

## 5. Release acceptance criteria

- Backend tests: all pass (29/29).
- Frontend: typecheck and build pass.
- App starts and login works against a seeded database.
- Release ZIP contains a single `independent-mit/` root, no secrets, no venv, no node_modules, no database/media/build output, and passes `unzip -t`; includes `SHA256SUMS.txt`.
- Documentation set complete and consistent with the code.
