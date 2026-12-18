# Administrator Guide — Independent MIT v1.0

This guide is for **administrators**, **professors**, **teaching assistants**, **graders**, **lab instructors** and **advisors**.

All academic data shipped with the platform is a draft marked **UNVERIFIED — REQUIRES ACADEMIC REVIEW**. Grades are independent assessment results, not official MIT grades.

---

## 1. Roles and access

| Role | Capabilities |
|------|--------------|
| Student | Own records, plans, timetables, registrations, submissions, grades, bookings, AI chats |
| Professor | Manage own courses, content, assessments, grading, office hours, discussions, knowledge sources |
| Teaching Assistant | Content, discussions, grading for assigned courses |
| Grader | Grading and review decisions for courses |
| Lab Instructor | Laboratory exercises/completions |
| Advisor | Read student progress and give recommendations |
| Administrator | Everything, plus users, roles, catalogue import, curriculum, audit log, Django admin |

Role-specific restrictions are enforced on the server, not only hidden in the interface. A user may hold several staff roles.

### Demo accounts (after seeding)

| Account | Password | Roles |
|---------|----------|-------|
| `student` | `StudentPass123!` | Student |
| `faculty` | `FacultyPass123!` | Professor, TA, Grader, Lab Instructor, Advisor |
| `admin` | `AdminPass123!` | Administrator + staff roles |

Reset demo passwords:

```bash
cd backend && .venv/bin/python manage.py seed_academic --reset-demo
```

---

## 2. Admin Dashboard

Sign in as an administrator and open **Admin** in the sidebar.

1. **Users & roles** — list accounts, search, activate/deactivate, grant or remove roles.
2. **Course catalog import** — paste or upload catalogue JSON; the server validates every entry and reports per-item errors. Entries marked verified must include a source reference.
3. **Create assessment** — choose course, type, rubric criterion names/points, allowed submission kinds, deadline, late policy, test cases (JSON), time limit (for timed quizzes), publish flag.
4. **Knowledge sources** — add sources for AI agents: title, source type, course, URL/file path, text content or excerpt, priority. Agents cite only sources available to the student's courses.
5. **Audit log** — recent actions: login, role change, catalogue import, record creation, grade finalization, review decisions.
6. **Django admin** (`http://127.0.0.1:8001/admin/`) — low-level access to every table for maintenance.

> The Admin Dashboard uses the same API as the main interface; Django admin is optional for maintenance.

---

## 3. Terms, catalog, offerings and curricula

### Sample data
`seed_academic` loads:

- terms: `2026F` (Fall 2026), `2027I` (IAP 2027), `2027S` (Spring 2027), `2027U` (Summer 2027),
- 14 subjects (6.100A, 6.100B, 6.101, 6.102, 6.1200, 6.1210, 6.1220, 6.1400, 6.1800, 6.1910, 6.3900, 6.4110, 18.06, 8.01),
- 8 offerings (sections with meeting times/rooms/instructors),
- curriculum `Course 6-3` version `vdraft-2026`.

Seeding is idempotent: running it again updates sample records and does not duplicate them.

### Changing data
Edit the JSON files:

- `academic_data/courses/sample-catalog.json`
- `academic_data/curricula/course-6-3.json`

Then run:

```bash
cd backend && .venv/bin/python manage.py seed_academic
```

The format is documented in `docs/DATA_IMPORT_FORMAT.md`.

### Curriculum versioning
Never edit a curriculum version that students already use. Create a new version (for example `vdraft-2027`) in the JSON file, assign it to new students, and keep earlier versions for existing records. The audit result for a student records which version was used.

### Academic review
Before relying on any subject or requirement as authoritative, an academic reviewer must check it against official sources and mark the entry verified with a source reference. Until then it stays labelled **UNVERIFIED**.

---

## 4. Courses and content

In **My Courses**, staff open the course workspace and can:

- create/edit weekly modules,
- add lectures (text notes, slides URL, PDF, external video link) and publish/hide them,
- add readings with type (textbook chapter, paper, article, internal note) and reference,
- add activities with completion tracking,
- upload resources,
- post announcements (optional course notification),
- create/update assessments (publish when ready).

Students in an offering see only published content.

---

## 5. Grading workflow

1. Student submits. Programming submissions run automated tests immediately when the sandbox is available.
2. Grader opens **Grades → Grading report** (or the submission list on the assessment).
3. Run grading:
   - **Auto:** sandbox tests + rubric heuristics (programming/lab).
   - **AI:** uses the configured model with the rubric and submission. Saved as *AI-assisted*, not final. If no model is configured the request is refused cleanly.
   - **Manual:** enter points per criterion and a comment.
4. Review the breakdown, then click **Finalize**. Only finalized grades count as official platform results and appear in the transcript as such.
5. If a student requests a review, accept (enter revised points and reason) or reject with a reason. An accepted review creates a **new grade version**; the previous finalized grade stays in history as a `GradeRevision`.
6. Grades are visible to the student with their status at every step.

Never change a finalized grade by editing the database. Use the review flow.

### Late policy per assessment
`blocked`, `allow_with_penalty` (percent), `manual_review`, or `accept`. Timed exams record start/end and whether the time limit passed.

---

## 6. AI faculty and knowledge sources

Agents: Professor, Teaching Assistant, Grader, Laboratory Instructor, Academic Advisor, Examination Officer.

- Each agent has a role prompt and a default scope (course-scoped or general).
- With `AI_PROVIDER=offline`, agents answer from the knowledge base, show **Offline knowledge-base mode** in the reply, and cite the sources used.
- With an OpenAI-compatible provider configured, the same sources are given to the model; citations are stored on the message.
- Staff can add sources in Admin Dashboard → **Knowledge sources** (title, course, type, URL, text, priority). Unpublished/inactive sources are ignored.
- AI grades require finalization. AI discussion replies are labelled. AI agents do not modify records, grades or plans.

See `docs/AI_AGENT_ARCHITECTURE.md`.

---

## 7. Laboratory sandbox

- Exercises have language (`python`, `c`, `cpp`, `riscv`), starter code, instructions, public/hidden tests and timeout.
- Checks available toolchains at request time; unavailable ones are reported, not faked.
- Runner mode (`LAB_USE_DOCKER`):
  - `auto` — Docker when present, else restricted local subprocess;
  - `true` — Docker only;
  - `false` — restricted local subprocess only.
- Local subprocess limits: CPU seconds, address space, file size, open files, no core dumps, cleared environment, temporary work directory, timeout.
- The sandbox is not a full security boundary on the host. See `docs/SECURITY_ARCHITECTURE.md`.

---

## 8. Backups, restore, upgrade

```bash
bash infrastructure/scripts/backup.sh
# → infrastructure/backups/imit-backup-YYYYmmdd-HHMMSS.tar.gz
```

The archive contains `backend/db.sqlite3` and `backend/media/` (if present), plus a small `manifest.txt`. Keep backups off the machine.

Restore (servers must be stopped):

```bash
bash infrastructure/scripts/stop.sh
bash infrastructure/scripts/restore.sh infrastructure/backups/imit-backup-YYYYmmdd-HHMMSS.tar.gz
bash infrastructure/scripts/start.sh
```

PostgreSQL backups: use `pg_dump` with your `DATABASE_URL`; the script backs up SQLite only and says so when another database is configured.

---

## 9. Docker deployment

`docker-compose.yml` defines `db` (PostgreSQL 17), `backend`, and `frontend` (nginx serving the built React app and proxying `/api`, `/media`, `/admin`).

```bash
cp .env.example .env      # set DJANGO_SECRET_KEY, DJANGO_DEBUG=false, strong POSTGRES_PASSWORD
docker compose up -d --build
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py seed_academic
```

- Frontend: http://localhost:8080
- Backend (direct): http://127.0.0.1:8001
- Database is not published to the host.

The compose stack was built and tested on Ubuntu 26.04 with Docker Engine 29.10.2 and Docker Compose v5.8.1 (see `docs/PROJECT_STATUS.md`). The stack always uses PostgreSQL, even if your local `.env` sets `DATABASE_URL=sqlite:///db.sqlite3`.

For any public deployment add HTTPS (reverse proxy + certificate), set `DJANGO_DEBUG=false`, a strong `DJANGO_SECRET_KEY` and `DJANGO_ALLOWED_HOSTS`, and change all demo passwords. See `docs/DEPLOYMENT_ARCHITECTURE.md`.

---

## 10. Optional integrations

- **Moodle:** boundary described in `integrations/moodle/README.md`. Not active in v1.0. Env variables `MOODLE_BASE_URL`, `MOODLE_TOKEN`, `MOODLE_COURSE_MAP` are reserved.
- **Jupyter:** boundary described in `integrations/jupyter/README.md`. Not active in v1.0; the Laboratory app covers code execution today.

---

## 11. Catalogue import JSON (short form)

```json
{
  "subjects": [
    {
      "code": "6.101",
      "title": "Fundamentals of Programming",
      "department": "EECS",
      "units": 12,
      "lecture_hours": 4,
      "lab_hours": 2,
      "description": "...",
      "prerequisites": ["6.100A"],
      "syllabus": "Week 1: ...",
      "objectives": ["..."],
      "source_label": "Independent draft",
      "source_reference": "https://example.edu/...",
      "verified": false
    }
  ]
}
```

Full schema: `docs/DATA_IMPORT_FORMAT.md`.

---

## 12. Health checks and logs

- `GET /api/health/` — liveness (no auth).
- AI status: `GET /api/ai/status/` (authenticated).
- Lab capabilities: `GET /api/labs/capabilities/` (authenticated).
- Local logs: `/tmp/imit-backend.log`, `/tmp/imit-frontend.log` (written by `start.sh`).
- `GET /api/schema/` — API overview if enabled by the deployment.

---

## 13. Test the installation

```bash
cd backend && .venv/bin/python manage.py test tests
cd frontend && npm run typecheck && npm run build
```

All 29 backend tests should pass. Frontend typecheck and build should finish without errors.
