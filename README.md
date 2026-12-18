# Independent MIT — Integrated University Academic & Learning Management System

**Version 1.0** · An independent digital campus for structured undergraduate self-education, modelled on the MIT Course 6-3 Computer Science and Engineering curriculum.

> **Important:** Independent MIT is an **independent** educational platform. It is **not** an official MIT product. It does not make you an MIT student and it does not award MIT degrees, official MIT grades or MIT certificates. All grades are independent assessment results. The sample course data is marked **UNVERIFIED — REQUIRES ACADEMIC REVIEW**.

---

## 1. What is Independent MIT?

Independent MIT is one connected web application with twelve academic applications behind a single login:

| # | Application | What it does |
|---|-------------|--------------|
| 01 | **Class Planner** | Weekly timetable from real meeting data. Finds conflicts, generates conflict-free schedules, supports personal study sessions and exports ICS. |
| 02 | **Degree Audit** | Rules engine that checks completed records against a versioned curriculum. |
| 03 | **Academic Planner** | Multi-semester plan (Fall, IAP, Spring, Summer) with prerequisite-order checking, unit totals and plan comparison. |
| 04 | **Course Catalog** | Subject database with units, prerequisites, syllabus, objectives, source labels and version history. |
| 05 | **Academic Calendar** | Calendar for terms, classes, deadlines, examinations, office hours and personal events. |
| 06 | **Learning (LMS)** | Course workspaces with weekly modules, lectures, readings, activities, resources, announcements and assessments. |
| 07 | **Assessment & Grading** | Problem sets, proofs, programming assignments, lab reports, projects, quizzes, examinations, submissions, rubrics and grading. |
| 08 | **AI Faculty** | Six agents that answer from course knowledge sources and cite them. Supports offline knowledge-base mode and optional OpenAI-compatible models. |
| 09 | **Laboratory & Computing** | Code execution for Python, C, C++ and RISC-V simulation, with exercises, automated tests and attempt history. |
| 10 | **Academic Records** | Transcript, semester reports, learning outcomes and mastery records. |
| 11 | **Discussions & Office Hours** | Course question boards, accepted answers, AI replies and appointment booking. |
| 12 | **Course Intelligence** | Study-time tracking, assessment analytics, mastery, weak-topic detection and workload recommendations. |

Shared services include accounts and roles, notifications, audit logs, file storage, calendar, degree-audit engine, code execution, AI orchestration and backup scripts.

---

## 2. Choose an installation method

Independent MIT can be installed on any compatible computer.

| Installation method | Best for | Database | Recommended? |
|---|---|---|---|
| Local Python + Node.js | Development and simple local use | SQLite by default | Yes |
| Docker Compose | Portable self-hosting | PostgreSQL | **Recommended** |
| Production Docker Compose | Domain-based HTTPS deployment | PostgreSQL | For production-style hosting |

**My recommendation:** Use Docker Compose if you want to clone the repository onto different computers and have a consistent installation.

The application runs on the computer where you install it. GitHub stores the source code; it does not run or host the application.

---

## 3. Software requirements

### Option A: Local installation

- Linux (developed on Ubuntu; macOS should work too).
- Python 3.12 or newer.
- `pip` and `venv`.
- Node.js 20 or newer.
- `npm`.
- Optional: `gcc` and `g++` for C/C++ labs.
- Optional: RISC-V toolchain (`riscv64-linux-gnu-gcc` and `qemu-riscv64`).

### Option B: Docker installation

- Docker Engine.
- Docker Compose plugin.
- An internet connection for the initial image builds and package downloads.
- Ports 8080 and 8001 available for the local Docker Compose stack.

You do **not** need a separate database server, AI API key or Moodle installation to get started.

The default setup supports offline AI mode.

---

## 4. Get the source code

You can install Independent MIT on your current computer or another compatible computer.

Open a terminal and run:

```bash
git clone https://github.com/ka-0x/independent-mit.git
cd independent-mit
```

To check that you are in the correct directory:

```bash
ls
```

You should see files and directories such as:

```text
README.md
backend/
frontend/
academic_data/
docs/
infrastructure/
integrations/
docker-compose.yml
compose.production.yaml
```

### Updating an existing installation

To download the latest source-code changes:

```bash
cd independent-mit
git pull origin main
```

Back up your database and uploaded files before updating an installation that contains important academic records.

---

## 5. Install and start — simple local installation

This is the simplest way to run Independent MIT without Docker.

From the project directory:

```bash
bash infrastructure/scripts/setup.sh
```

The setup script creates the local environment, installs dependencies and seeds academic data.

After setup, start the application:

```bash
bash infrastructure/scripts/start.sh
```

Open your browser:

**http://127.0.0.1:5173**

The services run at:

| Service | Address |
|---|---|
| React frontend | http://127.0.0.1:5173 |
| Django backend | http://127.0.0.1:8001 |
| Django admin | http://127.0.0.1:8001/admin/ |

Port 8001 is used by default because port 8000 is often occupied by other tools.

To stop the application:

```bash
bash infrastructure/scripts/stop.sh
```

### Demo accounts

The local academic seed command creates these demonstration accounts:

| Username | Password | Role |
|---|---|---|
| `student` | `StudentPass123!` | Student |
| `faculty` | `FacultyPass123!` | Professor, TA, Grader, Lab Instructor, Advisor |
| `admin` | `AdminPass123!` | Administrator |

Change the demonstration passwords before using the application for personal academic records.

You can also register as a student through the login page. Staff roles are assigned by an administrator.

---

## 6. Install and start — Docker Compose (recommended)

Docker Compose provides a consistent installation across compatible computers.

It runs the application in containers and uses PostgreSQL instead of the default SQLite database.

### Step 1: Check Docker

Run:

```bash
docker --version
docker compose version
```

Both commands should return version information.

If Docker is not installed, install Docker Engine and the Compose plugin for your operating system before continuing.

### Step 2: Create your environment file

From the project root:

```bash
cp .env.example .env
```

Open `.env`:

```bash
nano .env
```

Set at least the following values:

- `DJANGO_SECRET_KEY` — generate a long random secret.
- `POSTGRES_PASSWORD` — choose a strong database password.
- `IMIT_DOCKER_ALLOWED_HOSTS` — the hostnames allowed to access the backend.
- `IMIT_DOCKER_CORS_ORIGINS` — the frontend origins allowed to communicate with the backend.

Generate a Django secret with:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(50))"
```

Copy the generated value into `DJANGO_SECRET_KEY`.

Keep `.env` private. Never commit it to GitHub.

### Step 3: Build and start the application

Run:

```bash
docker compose up -d --build
```

The first build may take some time because Docker needs to download images and install dependencies.

### Step 4: Apply database migrations

```bash
docker compose exec backend python manage.py migrate --noinput
```

The backend also runs migrations on startup. Running this command again is safe.

### Step 5: Seed academic data

```bash
docker compose exec backend python manage.py seed_academic
```

This creates the sample academic courses, curriculum and demonstration accounts.

### Step 6: Check that the application is running

```bash
docker compose ps
```

Check the backend health endpoint:

```bash
curl http://127.0.0.1:8080/api/health/
```

The expected response is similar to:

```json
{
  "status": "ok",
  "service": "independent-mit",
  "version": "1.0.0"
}
```

### Step 7: Open Independent MIT

| Service | Address |
|---|---|
| Application | http://127.0.0.1:8080 |
| Backend API | http://127.0.0.1:8001 |
| Django admin | http://127.0.0.1:8001/admin/ |

Sign in using one of the demonstration accounts from Section 5.

### Step 8: View application logs

```bash
docker compose logs -f backend
```

```bash
docker compose logs -f frontend
```

```bash
docker compose logs -f db
```

### Step 9: Stop the application

To stop the containers without deleting your academic data:

```bash
docker compose stop
```

Or remove the containers and network while preserving database and media volumes:

```bash
docker compose down
```

> **Important:** Do not run `docker compose down -v` unless you intentionally want to delete the persistent database and uploaded-file volumes.

To start the application again:

```bash
docker compose up -d
```

---

## 7. Production deployment

Independent MIT includes a separate production deployment configuration.

Files include:

- `compose.production.yaml`
- `.env.production.example`
- `backend/config/settings_production.py`
- `infrastructure/docker/backend.production.Dockerfile`
- `infrastructure/docker/frontend.production.Dockerfile`
- `infrastructure/docker/nginx.production.conf`
- `infrastructure/docker/Caddyfile`

The production configuration uses:

- Django with Gunicorn.
- PostgreSQL.
- Caddy for automatic HTTPS.
- Secure production settings.
- Non-root application containers.
- Restricted container permissions.
- Authenticated media downloads.
- Public registration disabled.
- Public lab execution disabled.
- Backup and restore scripts.

### Production installation

Start by reviewing:

```text
docs/PRODUCTION_DEPLOYMENT.md
docs/PRODUCTION_SECURITY.md
docs/BACKUP_AND_RESTORE.md
```

The production configuration requires a properly configured domain and HTTPS setup. It is separate from the local Docker Compose configuration.

Do not expose the local development configuration directly to the public internet.

---

## 8. Accessing Independent MIT from other devices

The application can be accessed from other devices on the same network.

For example, if Independent MIT is running on your computer, another device can open:

```text
http://HOST-COMPUTER-IP:8080
```

The host computer must remain powered on and connected to the network.

For access from outside your local network, use a properly secured remote-access solution such as a private VPN. Tailscale is one option for private access without purchasing a domain.

Do not expose development ports directly to the public internet.

---

## 9. What to do first

1. Sign in as `student`.
2. Open **Course Catalog** and explore the available courses.
3. Open **Class Planner** and generate a timetable.
4. Open **Academic Planner** and create a semester plan.
5. Open **My Courses** and explore a course workspace.
6. Open **Assignments** and submit a programming assignment.
7. Open **AI Faculty** and ask the Professor agent a course-related question.
8. Open **Laboratory** and run the Python warm-up exercise.
9. Open **Transcript** and download your academic report.

---

## 10. Configuration

The local setup uses `.env.example` as its environment template.

Important configuration variables include:

| Variable | Purpose |
|---|---|
| `DJANGO_SECRET_KEY` | Django application secret |
| `DATABASE_URL` | Database connection |
| `AI_PROVIDER` | AI provider selection |
| `AI_API_KEY` | Optional external AI API key |
| `AI_BASE_URL` | OpenAI-compatible API endpoint |
| `AI_MODEL` | Selected AI model |
| `LAB_USE_DOCKER` | Lab execution mode |
| `MOODLE_*` | Optional Moodle integration |

With `AI_PROVIDER=offline`, the platform works using its course knowledge base without requiring an external AI API.

Never commit `.env`, `.env.production` or other files containing real credentials.

---

## 11. How the main tasks work

**Import courses / change curriculum**

Edit the JSON files in `academic_data/`, including:

```text
academic_data/courses/sample-catalog.json
academic_data/curricula/course-6-3.json
```

Then run:

```bash
cd backend
.venv/bin/python manage.py seed_academic
```

Alternatively, use **Course Catalog → Import catalogue JSON**.

**Create an assessment**

Admin Dashboard → Create assessment. Choose the course, assessment type, rubric, submission types, deadline and optional JSON test cases.

**Submit an assignment**

Assignments → open an assignment → write code or text and/or upload files → Submit.

**Grade and review**

Grades → open a submission → use the Grader panel to run automatic, AI-assisted or manual grading.

**Talk to AI faculty**

AI Faculty → choose an agent and optionally a course → ask a question.

**Back up and restore**

For the local installation:

```bash
bash infrastructure/scripts/backup.sh
```

Restore using:

```bash
bash infrastructure/scripts/restore.sh infrastructure/backups/imit-backup-<timestamp>.tar.gz
```

For production, use the separate scripts:

```text
infrastructure/scripts/backup_production.sh
infrastructure/scripts/restore_production.sh
```

Stop the application before restoring a backup.

---

## 12. Tests

Backend tests:

```bash
cd backend
.venv/bin/python manage.py test tests
```

Frontend checks:

```bash
cd frontend
npm run typecheck
npm run build
```

The tests cover authentication, roles, catalogue imports, prerequisite checking, timetables, course workspaces, assessments, grading, transcripts, calendar events, AI faculty, discussions, office hours, laboratories, sandbox restrictions and security-related workflows.

---

## 13. Troubleshooting

| Problem | Fix |
|---|---|
| Cannot reach the server | Check that the backend and frontend are running. |
| Port 8001 or 5173 already in use | Stop the conflicting application or change the configured port. |
| Docker containers are unhealthy | Run `docker compose logs -f` to inspect the failing service. |
| `npm install` fails | Check your internet connection and retry. |
| C/C++ lab says toolchain missing | Install `gcc` and `g++`. |
| RISC-V exercise says unavailable | Install `gcc-riscv64-linux-gnu` and `qemu-user`. |
| AI answers use offline knowledge-base mode | Configure an external AI provider if desired. |
| Login says password is too short | Use a stronger password. |
| Database looks broken | Stop the application and restore a valid backup. |

---

## 14. Project layout

```text
independent-mit/
├── backend/                 Django API, applications, migrations and tests
├── frontend/                React, TypeScript and Vite interface
├── academic_data/           Course catalogue and curriculum data
├── infrastructure/
│   ├── docker/               Dockerfiles and server configuration
│   └── scripts/              Setup, start, stop, backup and restore
├── integrations/             AI, Moodle and Jupyter integration boundaries
├── docs/                     Architecture, security and deployment documentation
├── docker-compose.yml        Local Docker Compose configuration
├── compose.production.yaml   Production Docker Compose configuration
├── .env.example              Local environment template
├── .env.production.example   Production environment template
├── README.md
├── QUICK_START.md
├── USER_GUIDE.md
├── ADMIN_GUIDE.md
└── LICENSE
```

Architecture documents:

- `docs/SYSTEM_ARCHITECTURE.md`
- `docs/DATABASE_DESIGN.md`
- `docs/API_DESIGN.md`
- `docs/SECURITY_ARCHITECTURE.md`
- `docs/AI_AGENT_ARCHITECTURE.md`
- `docs/PRODUCTION_DEPLOYMENT.md`
- `docs/PROJECT_STATUS.md`

---

## 15. Security

Independent MIT includes:

- JWT authentication and Django password hashing.
- Role-based permissions.
- Restricted access to student records and submissions.
- Upload validation and size limits.
- Restricted laboratory execution.
- Audit logging.
- Separate production settings.
- Authenticated media downloads.
- Production registration disabled by default.
- Production lab execution disabled by default.

The production deployment has additional security controls, but it is not a substitute for ongoing security maintenance, monitoring and backups.

Review:

- `docs/PRODUCTION_SECURITY.md`
- `docs/PRODUCTION_DEPLOYMENT.md`
- `docs/BACKUP_AND_RESTORE.md`

Never publish secrets, database credentials or private environment files.

---

## 16. Licence

MIT License — see `LICENSE`.

Independent MIT is an independent project and is not affiliated with, endorsed by or officially associated with the Massachusetts Institute of Technology.# Independent MIT — Integrated University Academic & Learning Management System

**Version 1.0** · An independent digital campus for structured undergraduate self-education, modelled on the MIT Course 6-3 Computer Science and Engineering curriculum.

> **Important:** Independent MIT is an **independent** educational platform. It is **not** an official MIT product. It does not make you an MIT student and it does not award MIT degrees, official MIT grades or MIT certificates. All grades are independent assessment results. The sample course data is marked **UNVERIFIED — REQUIRES ACADEMIC REVIEW**.

---

## 1. What is Independent MIT?

Independent MIT is one connected web application with twelve academic applications behind a single login:

| # | Application | What it does |
|---|-------------|--------------|
| 01 | **Class Planner** | Weekly timetable from real meeting data. Finds conflicts, generates conflict-free schedules, supports personal study sessions, exports ICS. |
| 02 | **Degree Audit** | Rules engine that checks your completed records against a versioned curriculum: mandatory major, institute-wide, restricted electives, free electives and supplementary subjects. |
| 03 | **Academic Planner** | Multi-semester plan (Fall, IAP, Spring, Summer) with prerequisite-order checking, unit totals and plan comparison. No fixed four-year length. |
| 04 | **Course Catalog** | Subject database with units, prerequisites, syllabus, objectives, source labels, licence labels and version history. Supports search, filter, compare and JSON import. |
| 05 | **Academic Calendar** | One calendar for terms, classes, deadlines, examinations, office hours and personal events. Events come from the source apps (no duplicates). ICS import/export. |
| 06 | **Learning (LMS)** | A workspace per course: weekly modules, lectures and notes, readings, activities with progress, resources, announcements, assessments. |
| 07 | **Assessment & Grading** | Problem sets, proofs, programming assignments, lab reports, projects, quizzes and examinations. PDF/code/archive submissions, rubrics, sandboxed automated tests, AI-assisted or manual grading, grade reviews with immutable revision history. |
| 08 | **AI Faculty** | Six agents (Professor, Teaching Assistant, Grader, Laboratory Instructor, Academic Advisor, Examination Officer) that answer from course knowledge sources and cite them. Works offline in knowledge-base mode; connects to any OpenAI-compatible model when configured. |
| 09 | **Laboratory & Computing** | Isolated code execution for Python, C, C++ and RISC-V (simulation). Exercises with automated tests, attempt history, code playground. |
| 10 | **Academic Records** | Transcript (JSON + PDF), semester reports, learning outcomes and mastery records. Records are separated by origin. |
| 11 | **Discussions & Office Hours** | Course question boards with accepted answers and optional AI agent replies; office-hour slots and appointment booking. |
| 12 | **Course Intelligence** | Study-time tracking, assessment analytics, mastery from graded evidence only, weak-topic detection, workload comparison and recommendations. |

Shared services: accounts and roles, notifications, audit log, file storage, calendar, degree-audit engine, secure code execution, AI orchestration, backup scripts.

---

## 2. Software requirements

- **Linux** (developed on Ubuntu; macOS should work too)
- **Python 3.12 or newer** (tested on 3.14) with `pip` and `venv`
- **Node.js 20 or newer** (tested on 24) with `npm`
- Optional: **gcc** and **g++** for C/C++ labs (checked automatically)
- Optional: **Docker** (for the containerised sandbox and full Docker Compose deployment)
- Optional: a **RISC-V toolchain** (`riscv64-linux-gnu-gcc` + `qemu-riscv64`) for RISC-V simulation labs

You do **not** need a database server, an AI API key, or Moodle to start. The default setup uses a local SQLite file and offline AI mode.

---

## 3. Install and start (simple path)

Open a terminal in the `independent-mit` folder and run:

```bash
bash infrastructure/scripts/setup.sh     # first time only: creates .env, installs packages, seeds data
bash infrastructure/scripts/start.sh     # starts backend and frontend
```

Then open **http://127.0.0.1:5173** in your browser.

`start.sh` runs:
- backend  → http://127.0.0.1:8001  (Django API + admin site at `/admin/`)
- frontend → http://127.0.0.1:5173  (React interface, proxies `/api` to the backend)

Port 8001 is used by default because port 8000 is often occupied by other tools. To change it, see `infrastructure/scripts/start.sh` and `frontend/vite.config.ts` (`BACKEND_URL`).

### Demo accounts (created by seeding)

| Account | Password | Role |
|---------|----------|------|
| `student` | `StudentPass123!` | Student |
| `faculty` | `FacultyPass123!` | Professor, TA, Grader, Lab Instructor, Advisor |
| `admin` | `AdminPass123!` | Administrator |

Change these passwords, or create your own account with **Register as a student** on the login page. Staff roles are assigned only by an administrator (Admin Dashboard → Users & roles).

---

## 4. Docker Compose (optional local stack)

**This section is for local development and testing on one machine.** Docker Compose here uses Django's development server and plain HTTP. It is **not** a production deployment. For production requirements, see `docs/DEPLOYMENT_ARCHITECTURE.md` and section 11 below.

**Prerequisites:**
- Docker Engine with the Compose plugin (`docker --version`, `docker compose version`).
- Ports 8080 and 8001 free on `127.0.0.1`.

**1. Create the environment file:**

```bash
cp .env.example .env
```

**2. Edit `.env`.** Set at least these values:
- `DJANGO_SECRET_KEY` — a long random string (generate one with `python3 -c "import secrets; print(secrets.token_urlsafe(50))"`).
- `POSTGRES_PASSWORD` — a strong password. Use the same value in `DATABASE_URL` if you set it yourself. The Compose stack always uses PostgreSQL and ignores the SQLite default in `.env`.
- `IMIT_DOCKER_ALLOWED_HOSTS` and `IMIT_DOCKER_CORS_ORIGINS` — only change these when the stack is reached by another host name or URL (defaults cover `localhost` and `127.0.0.1`).
- Optional: `AI_PROVIDER`, `AI_API_KEY`, `AI_BASE_URL`, `AI_MODEL`.

The Compose stack forces `DJANGO_DEBUG=false`. The backend container also fixes `LAB_USE_DOCKER=false`, because it has no Docker socket; labs use the restricted local runner.

**3. Build and start the stack:**

```bash
docker compose up -d --build
```

**4. Apply database migrations** (the container also runs migrations on start; this command is safe to repeat):

```bash
docker compose exec backend python manage.py migrate --noinput
```

**5. Seed academic data** (creates the 14 sample courses, curriculum and demo accounts):

```bash
docker compose exec backend python manage.py seed_academic
```

**6. Check service health:**

```bash
docker compose ps
curl http://127.0.0.1:8080/api/health/
```

Expected health reply: `{"status": "ok", "service": "independent-mit", "version": "1.0.0"}`. `db` and `backend` show `healthy`; `frontend` shows `Up`.

**7. Access the application:**
- Interface: http://127.0.0.1:8080
- API direct: http://127.0.0.1:8001
- Django admin site: http://127.0.0.1:8001/admin/
- Demo accounts are listed in section 3. Change the passwords after first login.

**8. View logs:**

```bash
docker compose logs -f backend
docker compose logs -f frontend
docker compose logs -f db
```

**9. Stop the application without deleting data:**

```bash
docker compose stop      # stops the containers
docker compose down      # removes containers and network; keeps volumes
```

Do **not** use `docker compose down -v`. That option deletes the volumes `imit_pgdata` (database) and `imit_media` (uploads).

Note: after rebuilding or recreating only the `backend` container, restart `frontend` so nginx picks up the new backend address: `docker compose restart frontend`.

Stop the local scripts with `bash infrastructure/scripts/stop.sh` (see `QUICK_START.md`).

## 5. What to do first (five minutes)

1. **Sign in as `student`**.
2. **Course Catalog** → open `6.101` → *Register for this course* → choose the `2027S · Section 1` offering.
3. **Class Planner** → select the Spring 2027 term → *Create timetable* → add meetings from the offerings list → try *Generate schedules*.
4. **Academic Planner** → create a plan → add `6.101` in Spring 2027 (a prerequisite warning appears: `6.100A` is missing). Add `6.100A` in Fall 2026 to resolve it.
5. **My Courses → 6.101 → Open workspace** → read a lecture, mark an activity complete.
6. **Assignments → Programming Assignment 1** → paste code and submit → open the **Grading report** to see tests, rubric breakdown and AI-assisted feedback.
7. **AI Faculty** → choose the Professor agent, choose course `6.101`, and ask “How do I prove that a recursive function terminates?”
8. **Laboratory** → run the Python warm-up exercise.
9. **Transcript** → download the PDF.

---

## 6. Configuration

Copy `.env.example` to `.env` (the setup script does this) and edit:

- `DJANGO_SECRET_KEY` — long random string.
- `DATABASE_URL` — default `sqlite:///db.sqlite3`. For PostgreSQL use `postgres://USER:PASSWORD@HOST:5432/independent_mit`.
- `AI_PROVIDER`, `AI_API_KEY`, `AI_BASE_URL`, `AI_MODEL` — optional external AI (OpenAI-compatible). With `AI_PROVIDER=offline` the platform works fully; agents use the course knowledge base and say clearly what they cannot do.
- `LAB_USE_DOCKER` — `auto` (default), `true` (require Docker) or `false` (local restricted subprocess only).
- `MOODLE_*` — optional integration boundary; not needed.

Never commit `.env`.

---

## 7. How the main tasks work

**Import courses / change curriculum.** Edit the JSON files in `academic_data/` (`courses/sample-catalog.json`, `curricula/course-6-3.json`), then run:

```bash
cd backend && .venv/bin/python manage.py seed_academic
```

Or, as administrator, use **Course Catalog → Import catalogue JSON** (validation errors are reported per entry). Verified courses must include a `source_reference`. Use a new curriculum version when requirements change; old records keep their version.

**Create an assessment.** Admin Dashboard → *Create assessment*: choose course, type, rubric, submission types, deadline and optional JSON test cases. Enrolled students are notified and the deadline appears in their calendar.

**Submit an assignment.** Assignments → open → write code/text and/or upload files → Submit. Programming work runs in the sandbox immediately; written work is graded by the AI grader (if configured) or manually by a grader.

**Grade and review (staff).** Grades → open a submission → Grader panel: run *Auto*, *AI* or *Manual* grading, then *Finalize*. Students can request a review; accepting a review revises the grade and stores the previous grade in the audit history. Finalized grades are never overwritten silently.

**Talk to AI faculty.** AI Faculty → pick an agent and optionally a course → ask. Replies show the model mode (external model or offline knowledge base) and the cited sources. Course sources are managed in Admin Dashboard → Knowledge sources.

**Back up and restore.**

```bash
bash infrastructure/scripts/backup.sh      # writes infrastructure/backups/imit-backup-<timestamp>.tar.gz
bash infrastructure/scripts/restore.sh infrastructure/backups/imit-backup-<timestamp>.tar.gz
```

Stop the servers before restoring.

---

## 8. Tests

```bash
cd backend && .venv/bin/python manage.py test tests      # 29 acceptance tests
cd frontend && npm run typecheck && npm run build         # TypeScript check and production build
```

The backend tests cover: registration/login/roles, catalogue import validation, prerequisite detection (planner and audit), timetable conflicts and schedule generation, course workspaces and upload limits, programming submission → sandbox tests → AI-assisted grade → finalization → review → revision history, manual grading, late rules, timed examinations, transcript JSON/PDF, calendar events/ICS/dedupe, AI faculty offline answers with citations, discussions, office hours, Python/C/C++ lab runs, RISC-V unavailability handling, sandbox timeout, analytics and mastery rules.

---

## 9. Troubleshooting

| Problem | Fix |
|---------|-----|
| “Cannot reach the server” on login | Backend is not running. Run `bash infrastructure/scripts/start.sh`, or check `/tmp/imit-backend.log`. |
| Port 8001 or 5173 already in use | Stop the other program, or change the port in `start.sh` and `frontend/vite.config.ts`. |
| `npm install` fails | Check your internet connection, then run `cd frontend && npm install` again. |
| C/C++ lab says toolchain missing | Install `gcc` and `g++` (`sudo apt install build-essential`). Python labs work without them. |
| RISC-V exercise says unavailable | Install `gcc-riscv64-linux-gnu` and `qemu-user`; the simulation lab reports clearly when they are absent. |
| AI answers say “Offline knowledge-base mode” | No AI model is configured. Set `AI_PROVIDER=openai_compatible`, `AI_API_KEY`, `AI_BASE_URL`, `AI_MODEL` in `.env` and restart the backend. |
| Login says password too short / common | Use at least 8 characters and not a common password. |
| I forgot the admin password | Run `cd backend && .venv/bin/python manage.py seed_academic --reset-demo` to reset demo passwords. |
| Database looks broken after experiments | Stop servers, run `bash infrastructure/scripts/restore.sh <backup>`, or delete `backend/db.sqlite3` and run `cd backend && .venv/bin/python manage.py migrate && .venv/bin/python manage.py seed_academic`. |

---

## 10. Project layout

```
independent-mit/
├── backend/            Django 6 + DRF API (14 apps, migrations, tests, seed command)
├── frontend/           React 19 + TypeScript + Vite interface
├── academic_data/      Draft catalogue and curriculum JSON (UNVERIFIED)
├── infrastructure/     docker/, scripts/ (setup, start, stop, backup, restore, package), backups/
├── integrations/       ai_providers/ (OpenAI-compatible client), moodle/, jupyter/ (integration notes)
├── docs/               Requirements, architecture, database, API, security, AI, deployment, status
├── README.md, QUICK_START.md, USER_GUIDE.md, ADMIN_GUIDE.md
├── docker-compose.yml, .env.example, .gitignore, LICENSE
```

Architecture documents: `docs/SYSTEM_ARCHITECTURE.md`, `docs/DATABASE_DESIGN.md`, `docs/API_DESIGN.md`, `docs/SECURITY_ARCHITECTURE.md`, `docs/AI_AGENT_ARCHITECTURE.md`, `docs/DEPLOYMENT_ARCHITECTURE.md`. Current status and known limits: `docs/PROJECT_STATUS.md`.

---

## 11. Security summary

- JWT authentication, password hashing (Django), role-based permissions on every write endpoint.
- Students can only read/write their own plans, timetables, sessions, submissions and bookings.
- Upload allow-list and size limit; executable file types are rejected.
- Student code runs in a sandbox (Docker when available; otherwise a restricted subprocess with CPU/memory/file/process limits and a timeout).
- Audit log for logins, roles, records, grades, finalization and reviews.
- Secrets are read from `.env` only.

**Not yet production-hardened.** Do not expose this local deployment to the internet without HTTPS, strong credentials and a security review. See `docs/SECURITY_ARCHITECTURE.md`.

---

## 12. Licence

MIT License — see `LICENSE`. Includes a notice that Independent MIT is not affiliated with the Massachusetts Institute of Technology.
