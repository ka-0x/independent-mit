# Quick Start — Independent MIT v1.0

Get from a fresh download to a working digital campus in about five minutes.

## 1. Check requirements

```bash
python3 --version    # 3.12 or newer
node --version       # 20 or newer
npm --version
```

Optional: `gcc`, `g++` (C/C++ labs), Docker (containerised sandbox and deployment), RISC-V toolchain (simulation labs).

## 2. Run one command

```bash
cd independent-mit
bash infrastructure/scripts/setup.sh
```

`setup.sh` does these steps and stops on the first failure:

1. Creates `backend/.venv` and installs Python packages from `backend/requirements.txt`.
2. Copies `.env.example` to `.env` if `.env` does not exist and generates a random `DJANGO_SECRET_KEY`.
3. Runs database migrations.
4. Seeds the demo campus data: terms, 14 subjects, 8 offerings, curriculum `6-3 vdraft-2026`, demo accounts, sample learning content, assessments, lab exercises, office hours and discussions.
5. Runs `npm install` in `frontend/`.

## 3. Start the servers

```bash
bash infrastructure/scripts/start.sh
```

Wait until you see both addresses:

- Frontend → **http://127.0.0.1:5173**
- Backend API → **http://127.0.0.1:8001** (Django admin at http://127.0.0.1:8001/admin/)

Open the frontend address in your browser. The backend is reachable only from your machine (`127.0.0.1`).

Stop with `bash infrastructure/scripts/stop.sh` or Ctrl+C in the terminal.

## 4. Sign in

| Account | Password | Use it to see |
|---------|----------|---------------|
| `student` | `StudentPass123!` | Planner, courses, submissions, grades, AI faculty, labs, transcript |
| `faculty` | `FacultyPass123!` | Grading, courses, examinations, office hours |
| `admin` | `AdminPass123!` | Admin Dashboard, grading, users & roles, knowledge sources, audit log |

Or click **Register as a student** to create a new account.

## 5. A five-minute tour (as student)

1. **Course Catalog** → open a subject → **Register** for the Spring 2027 section.
2. **Class Planner** → select term → create timetable → generate schedules.
3. **Assignments** → open *Programming Assignment 1* → submit code → read the grading report.
4. **AI Faculty** → ask the Professor a question about your course.
5. **Laboratory** → run an exercise.
6. **Transcript** → download the PDF.

## 6. Optional settings

Edit `.env`:

- **AI model:** set `AI_PROVIDER=openai_compatible` and fill `AI_API_KEY`, `AI_BASE_URL`, `AI_MODEL`. Without this, AI agents answer in offline knowledge-base mode and say so.
- **PostgreSQL:** set `DATABASE_URL=postgres://...`. SQLite is the default.
- **Sandbox:** `LAB_USE_DOCKER=auto|true|false`.

Restart with `start.sh` after changing `.env`.

## 7. Common problems

| Symptom | Solution |
|---------|----------|
| `python3: command not found` | Install Python 3.12+. |
| `node: command not found` | Install Node.js 20+. |
| Permission denied on script | Run with `bash infrastructure/scripts/setup.sh`. |
| Port in use | Edit `infrastructure/scripts/start.sh` (backend port) and `frontend/vite.config.ts` (`BACKEND_URL`, default `http://127.0.0.1:8001`). |
| `setup.sh` says database already seeded | Normal: seeding is idempotent. Use `--reset-demo` in the seed command to reset demo passwords. |
| Frontend shows “Cannot reach the server” | Backend is not running; check `/tmp/imit-backend.log`. |
| AI says offline mode | No AI provider configured — expected without `.env` AI keys. |
| C/C++ or RISC-V lab unavailable | Toolchain not installed on this machine; Python labs always work. |

## 8. Data safety

- Demo data and your work live in `backend/db.sqlite3` and `backend/media/`.
- Back up: `bash infrastructure/scripts/backup.sh`.
- Restore (servers stopped): `bash infrastructure/scripts/restore.sh <backup-file>`.
- To start fresh, stop servers, delete `backend/db.sqlite3`, then run `cd backend && .venv/bin/python manage.py migrate && .venv/bin/python manage.py seed_academic`.

## 9. Remember

Independent MIT is not an official MIT product. Grades are independent assessment results, and catalogue/curriculum data is **UNVERIFIED — REQUIRES ACADEMIC REVIEW**.
