# API Design

Base URL: `http://127.0.0.1:8001/api/` (or through the frontend proxy at `/api/`).

- **Format:** JSON (except uploads = `multipart/form-data`, transcript PDF and ICS export).
- **Auth:** `Authorization: Bearer <access>` (SimpleJWT). Obtain tokens at `/api/auth/login/`; refresh at `/api/auth/refresh/`.
- **Pagination:** list endpoints return `{count, next, previous, results}` with page size 50. Use `?page=`.
- **Errors:** DRF standard bodies, e.g. `{"detail": "..."}` (401/403/404) or `{"field": ["message"]}` (400).
- **Throttling:** user 600 requests/min, anonymous 60 requests/min.
- **Permissions:** most endpoints require a logged-in user; write access is role-limited (see `USER_ROLES_AND_PERMISSIONS.md`).
- **Conventions:** filters via query params where supported (`?course=`, `?term=`, `?search=`); actions are `POST` on the collection or a custom path.

## 1. Identity and system

| Method & path | Purpose |
|---------------|---------|
| `GET /api/health/` | Liveness check (no auth) → `{"status":"ok","service":"independent-mit","version":"1.0.0"}` |
| `POST /api/auth/register/` | Create student account (`username`, `password`, `email`, names) |
| `POST /api/auth/login/` | `{username, password}` → `{access, refresh, user}` |
| `POST /api/auth/refresh/` | `{refresh}` → new access |
| `GET /api/auth/me/` | Current user, roles, profile |
| `GET /api/roles/` | List roles |
| `/api/users/` | UserViewSet — admin list/create/update, role assignment |
| `/api/profile/` | StudentProfileViewSet (own profile) |
| `/api/notifications/` | NotificationViewSet — own notifications; mark read |
| `/api/audit-logs/` | AuditLogViewSet — admin read |

## 2. Curriculum and catalog

| Method & path | Purpose |
|---------------|---------|
| `/api/departments/` | Departments (read; admin write) |
| `/api/programmes/` | Programmes |
| `/api/curriculum-versions/` | Curriculum versions |
| `/api/requirement-groups/`, `/api/degree-requirements/`, `/api/curriculum-courses/` | Curriculum structure |
| `/api/terms/` | Academic terms |
| `/api/courses/` | Course list/detail (search `?search=`, filter `?department=`) |
| `/api/prerequisites/` | Prerequisite edges |
| `/api/offerings/` | Offerings per term; filter `?term=` , `?course=` |
| `/api/meetings/` | Class meetings |
| `POST /api/catalog/import/` | Admin: import catalogue JSON (`{subjects: [...]}`); returns per-entry results |

## 3. Degree audit and planning

| Method & path | Purpose |
|---------------|---------|
| `GET /api/degree-audit/` | Audit for current student (optional `?version=`) → requirements, totals, prerequisite warnings, verification status |
| `/api/academic-plans/` | AcademicPlanViewSet (own plans) |
| `/api/plan-entries/` | PlanEntryViewSet (entries; validation returned by plan detail/validation) |
| `/api/timetables/` | TimetableViewSet — includes conflict info on detail |
| `/api/timetable-entries/` | TimetableEntryViewSet |
| `POST /api/timetables/generate-schedules/` | Body: `{term, offering_ids?, ...}` → ranked conflict-free schedules |

## 4. Calendar

| Method & path | Purpose |
|---------------|---------|
| `GET /api/calendar/events/` | Unified events (`start`, `end`, `kind` filters — see `calendar/views.py`) |
| `GET /api/calendar/export-ics/` | Export ICS |
| `POST /api/calendar/import-ics/` | Import ICS text |
| `/api/calendar-events/` | Personal CalendarEventViewSet |

## 5. Learning (LMS)

| Method & path | Purpose |
|---------------|---------|
| `GET /api/my-courses/` | Student's enrolled offerings with course summary |
| `GET /api/courses/<id>/workspace/` | Workspace (modules, lectures, readings, activities, resources, announcements, progress) for enrolled student or staff |
| `/api/enrolments/` | EnrolmentViewSet (register, list own) |
| `/api/modules/`, `/api/lectures/`, `/api/readings/`, `/api/activities/`, `/api/resources/`, `/api/announcements/` | CRUD; staff write, students read published items |
| `POST /api/lectures/<id>/complete/`, `POST /api/activities/<id>/complete/`, `POST /api/activities/<id>/uncomplete/` | Mark or unmark completion (own progress) |

## 6. Assessment and grading

| Method & path | Purpose |
|---------------|---------|
| `/api/assessments/` | CRUD; students see published assessments for enrolled courses |
| `POST /api/assessments/<id>/submit/` | Student submits (multipart: `code`, `text_answer`, `files`, multiple files allowed) |
| `/api/rubrics/`, `/api/rubric-criteria/` | Rubric management |
| `/api/submissions/` | Read-only submissions list/detail: own (students) or all (staff); includes files, test results, grade, components, feedback |
| `POST /api/submissions/<id>/grade/` | Grader/admin: body `{mode: "auto"|"ai"|"manual"|"revision", manual_scores?, feedback?, reason?, finalize?}` → graded submission summary |
| `POST /api/submissions/<id>/finalize/` | Grader/admin: finalize the grade (creates revision if a finalized grade changes) |
| `POST /api/submissions/<id>/review/` | Student: request a grade review `{reason}` |
| `POST /api/grade-reviews/<id>/resolve/` | Grader/admin: accept or reject with resolution; accepted review creates a new grade version and a `GradeRevision` snapshot |
| `/api/my-grades/` | Student grade list with status, breakdown, feedback and reviews |
| `GET /api/submissions/<submission_id>/revisions/` | Grade revision history (owner or staff) |
| `/api/exam-sessions/` and `POST /api/exam-sessions/start/` | Start a timed examination session |
| Feedback | Returned inside the submission/grade payload; stored as `Feedback` rows |

## 7. AI faculty

| Method & path | Purpose |
|---------------|---------|
| `/api/ai/agents/` | List agents (students read active agents) |
| `GET /api/ai/status/` | Whether a provider is configured and which model |
| `POST /api/ai/ask/` | Body: `{agent, message, course?, session?}` → creates/continues session, returns assistant message with `citations`, `mode`, `model` |
| `/api/ai/sessions/` | Own sessions and messages |
| `GET /api/ai/knowledge-search/?q=&course=` | Search accessible knowledge sources (retrieval preview) |
| `/api/knowledge-sources/` | Admin manage sources; staff read |

## 8. Laboratory

| Method & path | Purpose |
|---------------|---------|
| `GET /api/lab/capabilities/` | Available languages/toolchains and runner mode |
| `POST /api/lab/run/` | Playground run: `{language, code, stdin?}` → run result |
| `/api/lab-exercises/` | Exercises (list/detail; staff write) |
| `POST /api/lab-exercises/<id>/run/` | Run code against the exercise tests; creates a `LabSubmission` |
| `/api/lab-submissions/` | Attempt history (own) |

## 9. Academic records and intelligence

| Method & path | Purpose |
|---------------|---------|
| `/api/academic-records/` | Own records (add/edit completed records) |
| `GET /api/transcript/` | Transcript JSON for current student |
| `GET /api/transcript.pdf` | Transcript PDF download |
| `/api/semester-reports/` | Generate/list own semester reports |
| `/api/learning-outcomes/`, `/api/mastery-records/` | Outcomes and mastery |
| `/api/study-sessions/` | Log/list own study sessions |
| `GET /api/analytics/` | Study time, course performance, mastery, weak topics, recommendations |

## 10. Discussions and office hours

| Method & path | Purpose |
|---------------|---------|
| `/api/discussion-threads/` | Course threads (create, list, detail) |
| `GET|POST /api/discussion-threads/<id>/messages/` | List or add replies (staff may request an AI reply in the body) |
| `POST /api/discussion-threads/<id>/resolve/` | Mark thread resolved/unresolved |
| `/api/discussion-messages/` | Message update/delete (own) and staff hide |
| `POST /api/discussion-messages/<id>/accept/` | Accept an answer |
| `/api/office-hour-slots/` | Slots (staff create, students read) |
| `/api/office-hour-bookings/` | Book own slot; `POST /api/office-hour-bookings/<id>/cancel/` cancels a booking |

## 11. Example: login and submit

```bash
# 1. Login
curl -s -X POST http://127.0.0.1:8001/api/auth/login/ \
  -H 'Content-Type: application/json' \
  -d '{"username":"student","password":"StudentPass123!"}'
# → {"access":"...","refresh":"...","user":{...}}

# 2. List my courses
curl -s http://127.0.0.1:8001/api/my-courses/ -H "Authorization: Bearer $ACCESS"

# 3. Submit a programming answer
curl -s -X POST http://127.0.0.1:8001/api/submissions/ \
  -H "Authorization: Bearer $ACCESS" -F assessment=1 -F code=@solution.py
```

## 12. Frontend usage

`frontend/src/services/api.ts` exposes `api.get/post/patch/del/upload/rawGet`, `results(payload)` for paginated lists and `apiBase()`. Tokens are stored under `imit_tokens`; on 401 the client tries refresh once, then signs out.

## 13. Versioning and CORS

No URL version prefix in v1.0; the API is versioned with the application (1.0.0) and a breaking change would add `/api/v2/`. CORS allows the origins in `CORS_ALLOWED_ORIGINS` (defaults: `http://localhost:5173`, `http://127.0.0.1:5173`, `http://localhost:8080`, `http://127.0.0.1:8080`).
