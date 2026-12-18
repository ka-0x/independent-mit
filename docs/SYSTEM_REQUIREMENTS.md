# System Requirements

## 1. Functional requirements (by application)

### FR-01 Accounts and access
- Register with username and password (validation rules applied); sign in; refresh session; sign out.
- Roles: student, professor, teaching assistant, grader, lab instructor, advisor, administrator.
- Administrators assign roles; staff access is checked on the server.
- Audit log records security- and grade-relevant actions.
- Notifications inform users about deadlines, grades, reviews and announcements.

### FR-02 Course Catalog
- Store subjects with code, title, department, units, lecture/lab hours, description, syllabus, learning objectives, source label, source reference, licence, version and verification status.
- Prerequisites between subjects.
- Offerings per term with section, instructors, capacity, meeting times/rooms.
- Search, filter, compare, view version history.
- Import catalogue JSON (admin) with per-entry validation; verified entries require a source reference.
- Register a student in an offering (prerequisite check; capacity shown).

### FR-03 Degree Audit
- Evaluate completed records against a versioned curriculum.
- Requirement kinds: specific courses, course set, elective units, total units, any-course count, plus placeholder requirements.
- Report per-requirement status, earned and remaining units, outstanding courses, and placeholder labels.
- Check prerequisite integrity of completed records.
- Records have origin: `internal`, `transfer`, `external`.

### FR-04 Academic Planner
- Multiple named plans per student, each covering a chosen sequence of terms.
- Add/remove subjects per term; detect missing prerequisites across terms, duplicate subjects, unknown subjects and non-offered subjects.
- Totals per term and overall; comparison of two plans.
- Adopt a plan as active.
- Not tied to a fixed number of years.

### FR-05 Class Planner
- Create timetables per term; add entries from actual sections/meetings.
- Detect overlapping meetings.
- Generate conflict-free schedules from selected offerings, ranked.
- Add personal study sessions (clearly separate from academic meetings).
- Export timetable as ICS; sync selected entries to the calendar.

### FR-06 Academic Calendar
- Unified calendar events with type, date/time, course, source app, location, description.
- Events from classes, assessments, examinations, office-hours bookings and milestones appear without duplication.
- Create/update/delete personal events; import/export ICS.

### FR-07 Learning (LMS)
- Course workspace per enrolment: modules, lectures, readings, activities, resources, announcements.
- Completion tracking for activities.
- Staff create/edit/publish content and upload resources (allow-listed types, size limit).

### FR-08 Assessment & Grading
- Assessment types: problem set, proof, programming, lab report, project, quiz, midterm, final, participation.
- Deadline, late policy (`blocked`, `allow_with_penalty`, `manual_review`, `accept`), max points, rubric, allowed submission types.
- Submissions with text, code and files; size and extension checks; late detection and penalty.
- Programming/lab grading uses automated tests (public/hidden) and rubric heuristics.
- AI-assisted grading for written work when a model is configured; marked AI-assisted; not final.
- Manual grading per criterion with comments.
- Finalization by staff; finalized grades immutable except through a review that creates a new revision; history kept.
- Timed examinations with server-side time check and auto-submit state.
- Student grade views, feedback view, grading report, review request.

### FR-09 AI Faculty
- Six agents with defined roles and prompts.
- Course-scoped knowledge retrieval with citations.
- Conversations saved with messages, agent, course.
- Offline knowledge-base mode with explicit statement when no model is configured; optional OpenAI-compatible provider.
- AI discussion replies when requested by staff; labelled as AI.

### FR-10 Laboratory
- Exercises with language, starter code, instructions, tests, timeout, points.
- Run in Python, C, C++, RISC-V simulation; report unavailable toolchains honestly.
- Playground run with code and language.
- Attempt history with results.

### FR-11 Academic Records
- Transcript JSON and PDF with completed records, units, grades, origin labels and disclaimer.
- Semester report snapshots (assessment average, learning progress, submission counts).
- Learning outcomes and mastery records per subject.

### FR-12 Course Intelligence
- Study time from study sessions and completions.
- Assessment averages from graded assessments only.
- Mastery from graded evidence only; weak topics and recommendations.
- Workload comparison across enrolled courses.

### FR-13 Discussions & Office Hours
- Course threads and replies; accept answer; hide message (staff); AI reply (staff-triggered).
- Office-hour slots with host, time, location, capacity; booking and cancellation; calendar linkage.

### FR-14 Administration and operations
- Admin dashboard for users/roles, catalogue import, assessment creation, knowledge sources, audit log.
- Management command to seed data; idempotent, `--reset-demo` option.
- Backup and restore scripts; setup, start, stop scripts; packaging script.
- Docker Compose stack and Dockerfiles.

## 2. Non-functional requirements

| ID | Requirement |
|----|-------------|
| NFR-01 | Local-first: full function without internet, external AI or Docker (offline AI mode; SQLite). |
| NFR-02 | Security: JWT auth, hashed passwords, server-side role checks, upload allow-list and size limit, sandbox limits, audit log. |
| NFR-03 | Privacy: data stays in local database and media folder; no telemetry. External AI only when configured. |
| NFR-04 | Auditability: grades versioned; AI messages store mode, model and citations; audit log for sensitive actions. |
| NFR-05 | Performance: page API responses under about one second on demo data; pagination for lists. |
| NFR-06 | Usability: responsive layout; keyboard-reachable controls; visible focus; contrast in light and dark themes; plain-English labels. |
| NFR-07 | Portability: Linux, macOS; Python 3.12+; Node 20+; SQLite or PostgreSQL. |
| NFR-08 | Maintainability: Django apps per domain; service modules for engine logic; typed React; automated tests. |
| NFR-09 | Honesty: labels for unverified data, independent grades, AI-assisted status and offline mode. |
| NFR-10 | Documentation: README, quick start, user and admin guides, architecture and status documents. |

## 3. Constraints

- Docker Compose stack verified on an Ubuntu 26.04 Docker host; local subprocess sandbox is still the default in the local path.
- No RISC-V toolchain on the original build machine: RISC-V lab correctly reports unavailable.
- Django development server is used for the local stack; production deployment needs a WSGI server and HTTPS reverse proxy.

## 4. Acceptance

Acceptance is covered by 29 backend tests (`backend/tests/test_workflows.py`) and a passing frontend typecheck and production build. See `PROJECT_STATUS.md`.
