# System Architecture

## 1. High-level view

```
┌──────────────────────────────────────────────────────────────────────┐
│ Browser — React 19 SPA (TypeScript, Vite)                            │
│  Layout + 28 pages + 12 application modules                          │
│  api.ts: fetch wrapper, JWT attach/refresh, upload helper            │
└───────────────┬──────────────────────────────────────────────────────┘
                │ HTTP JSON / multipart  (Vite proxy in dev, nginx in Docker)
┌───────────────▼──────────────────────────────────────────────────────┐
│ Django 6 + DRF — 14 apps under /api/                                 │
│  identity · curriculum · catalog · degree_audit · academic_planner   │
│  class_planner · calendar · learning · assessment · ai_faculty       │
│  laboratories · records · discussions · intelligence                 │
│  cross-cutting: permissions, services, sandbox runner, AI client     │
└───────┬───────────────┬──────────────────┬───────────────────────────┘
        │               │                  │
   SQLite / PostgreSQL  media/        sandbox subprocess / Docker
        │               │                  │
        └───────────────┴──── data/ ───────┘
             backend/db.sqlite3, backend/media/
```

## 2. Repository layout

```
independent-mit/
├── backend/
│   ├── config/            settings.py, urls.py, wsgi.py, asgi.py
│   ├── apps/
│   │   ├── identity/      User, Role, StudentProfile, Notification, AuditLog, auth views
│   │   ├── curriculum/    Department, AcademicProgramme, CurriculumVersion, RequirementGroup,
│   │   │                  DegreeRequirement, AcademicTerm, seed_academic command
│   │   ├── catalog/       Course, CourseVersion, Prerequisite, CourseOffering, ClassMeeting,
│   │   │                  CurriculumCourse, catalog_import
│   │   ├── degree_audit/  audit engine + /api/degree-audit/
│   │   ├── academic_planner/ AcademicPlan, PlanEntry + validation service
│   │   ├── class_planner/ Timetable, TimetableEntry, conflict detection, schedule generator
│   │   ├── calendar/      CalendarEvent, unified events, ICS import/export
│   │   ├── learning/      Enrolment, modules, lectures, readings, activities, resources, announcements
│   │   ├── assessment/    assessments, rubrics, submissions, tests results, grades, reviews, revisions
│   │   ├── ai_faculty/    agents, sessions, messages, knowledge sources, retrieval, ask endpoint
│   │   ├── laboratories/  lab exercises, sandbox runner, capabilities
│   │   ├── records/       academic records, transcript JSON/PDF, semester reports, outcomes, mastery
│   │   ├── discussions/   threads, messages, office-hour slots and bookings
│   │   └── intelligence/  study sessions, analytics endpoint
│   ├── tests/test_workflows.py
│   ├── requirements.txt, manage.py
├── frontend/
│   ├── src/main.tsx, App.tsx
│   ├── src/services/api.ts
│   ├── src/hooks/useAuth.tsx, useApi.ts
│   ├── src/components/ui.tsx
│   ├── src/layouts/Layout.tsx
│   ├── src/applications/*.tsx  (28 pages / modules)
│   └── src/styles/{tokens,base,components}.css
├── academic_data/courses/sample-catalog.json, curricula/course-6-3.json
├── integrations/ai_providers/client.py, moodle/, jupyter/
├── infrastructure/docker/*, scripts/*
├── docs/*
└── README, QUICK_START, USER_GUIDE, ADMIN_GUIDE, docker-compose.yml, .env.example
```

## 3. Backend layering

- **Models** hold structure and simple invariants (unique constraints, choices).
- **Serializers** validate input and shape output; nested/derived fields are read-only.
- **Views / viewsets** enforce permissions and scope querysets by user. Function views exist for cross-cutting or non-CRUD endpoints (`/api/degree-audit/`, `/api/analytics/`, `/api/my-courses/`, `/api/my-grades/`, `/api/transcript/`, `/api/ai/ask/`, `/api/lab/run/`, `/api/calendar/events/`, `/api/calendar/export-ics/`, `/api/calendar/import-ics/`, `/api/catalog/import/`, `/api/health/`).
- **Services** contain pure domain logic so it can be tested and reused:
  - degree audit evaluator,
  - planner prerequisite/unit validator,
  - timetable conflict detector and schedule generator,
  - calendar projection builder and ICS helpers,
  - auto-grader (test runner + heuristics),
  - sandbox runner,
  - AI retrieval and provider client.

## 4. Cross-application data flow

- **Curriculum → everything:** catalog prerequisites, audit requirements, planner validation.
- **Catalog offerings → enrolment → learning workspace, assessments, timetable, calendar.**
- **Submissions → grades → mastery → analytics → advisor recommendations.**
- **Office-hour bookings → calendar.**
- **Knowledge sources (managed by admin) → AI agents → AI messages with citations.**
- **Audit log** receives events from identity, catalog import, records and assessment.

No application sends writes to another through HTTP; they share the database and services inside one Django process/transaction.

## 5. Frontend architecture

- `useAuth` holds tokens and the current user (`/api/auth/me/`), exposes login/logout.
- `useApi` is a small fetch-state hook (`data`, `loading`, `error`, `reload`).
- `Layout` renders the sidebar (12 apps grouped, Admin for admins, Settings), top bar breadcrumb, notifications menu, theme toggle and sign-out.
- Pages are functional components using shared `ui.tsx` primitives: `Card`, `PageHeader`, `Empty`, `Loading`, `Notice`, `Badge`, `Modal`, `Tabs`, `Table`, `Stat`, `Markdown` (simple safe renderer).
- Styling uses CSS variables in `tokens.css`; theme `data-theme="dark"` on the document element.
- Routes are declared in `App.tsx`; unauthenticated users are redirected to `/login`.

## 6. Runtime topology (local)

| Process | Address | Notes |
|---------|---------|-------|
| Django runserver | 127.0.0.1:8001 | started by `start.sh`; proxies in Vite point here |
| Vite dev server | 127.0.0.1:5173 | serves SPA; proxies `/api`, `/media` to backend |
| Database | backend/db.sqlite3 | PostgreSQL if `DATABASE_URL` is set |

The `start.sh` script exports `BACKEND_URL` to Vite, so changing `IMIT_BACKEND_PORT` is enough for the proxy to follow. `frontend/vite.config.ts` also reads `BACKEND_URL` directly.

## 7. Error handling and consistency

- Validation errors return HTTP 400 with DRF field messages; the frontend shows the message text.
- Permission failures return 403; unauthenticated return 401.
- Upload errors (type/size) return 400 with a clear message.
- Sandbox or AI provider failures are stored on the object (error field) or returned as a clean error; they never crash the request.
- Grade finalization/review changes run in transactions and write audit entries.

## 8. Extensibility points

- New assessment type: add a choice and, if needed, a grading branch in the assessment service.
- New requirement kind: add kind + evaluator branch in the audit service; extend JSON format.
- New AI provider: implement the same `chat(messages)` interface as the existing OpenAI-compatible client.
- Moodle/Jupyter sync: new integration module that maps external ids to `Course`/`CourseOffering`; see `integrations/*/README.md`.
