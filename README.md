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
