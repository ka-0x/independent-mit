# User Guide — Independent MIT v1.0

This guide is for **students**. Staff and administrators: see `ADMIN_GUIDE.md`.

The platform is independent. It does not make you an MIT student, and it does not issue MIT degrees or official MIT grades. All grades are independent assessment results. Curriculum and catalogue data is a draft marked **UNVERIFIED — REQUIRES ACADEMIC REVIEW**.

---

## 1. Account and navigation

- **Register:** On the login page, click **Register as a student**. Use at least 8 characters and a password that is not common.
- **Sign in / out:** Top bar → **Sign out**.
- **Sidebar:** Lists all twelve applications. On a small screen, press **☰** to open it.
- **Theme:** Top bar → **◐ Dark** switches light/dark.
- **Notifications:** Top bar → **Notifications** shows deadlines, grades, reviews and announcements.
- **Settings:** Change name, email, theme preference and password.

New student accounts start with the **Course 6-3: Computer Science and Engineering (Independent Programme)** curriculum. An administrator can assign a different curriculum.

---

## 2. Course Catalog (App 04)

Search by text, department or units. Open a subject to see:

- units and lecture/lab structure,
- prerequisites (each with a reason if missing),
- description, syllabus topics, learning objectives,
- source label, licence and version history,
- whether the entry is **verified** or **unverified** draft data.

To study a subject, open it, select an offering in the current term and click **Register for this course**. Registration checks prerequisites against your completed records; a missing prerequisite shows as a warning/block and appears in the Academic Planner as well.

If you are enrolled in an offering, it appears in **My Courses**.

---

## 3. Degree Audit (App 02)

Shows how your completed and in-progress records map to the curriculum:

- **Mandatory major subjects**, **institute-wide requirements**, **restricted electives**, **free elective units**, **supplementary subjects** and total units.
- Status per requirement: satisfied, in progress, or outstanding, with the subjects that would fill it.
- Prerequisite check: flags any completed subject whose prerequisite was never completed.
- Placeholder requirements are labelled as placeholders.

Use **Add record** to add transfer credit or a completed subject (subject, term, grade, source). Records have an origin (`internal`, `transfer`, `external`), so independent work and outside coursework stay clearly separated.

The audit uses one curriculum version. Later versions are stored separately, so past results do not change when requirements change.

---

## 4. Academic Planner (App 03)

Plan several terms in advance (Fall, IAP, Spring, Summer — not tied to four years).

- Create a plan; select its term sequence.
- Add a subject to a term. The planner checks:
  - prerequisite order across terms,
  - whether the subject is in the catalogue and offered in that term,
  - duplicate subjects and unit load per term.
- Warnings explain what is missing (for example “prerequisite 6.100A is not planned before 2027S”).
- View unit totals per term and overall, and compare two plans.
- Choose **Adopt** to make a plan the active one.

Plan status never overrides the audit: the audit only counts **completed records**.

---

## 5. Class Planner (App 01)

Builds a weekly timetable from real meeting data (no invented times).

1. Select term, create a timetable.
2. Add sections/meetings from the offered subjects.
3. The grid shows time conflicts immediately.
4. **Generate schedules** searches conflict-free combinations and shows them ranked (fewest days, shortest gaps).
5. Add personal **study sessions** (not academic meetings) to see total weekly load.
6. Export the timetable as an `.ics` file or sync from the Academic Calendar.

The Class Planner does not replace registration. Register in the Catalog or My Courses.

---

## 6. Academic Calendar (App 05)

One calendar, filtered by type: classes, deadlines, examinations, office hours, milestones and personal events.

- Class meetings, assessment deadlines, exam windows and booked office hours are pulled from their source apps, so they are not duplicated.
- Add, edit or delete personal events and reminders.
- Export `.ics` to any calendar app; import an `.ics` file.
- Upcoming items are shown on the Dashboard.

---

## 7. Learning / LMS (App 06)

**My Courses** lists enrolled courses. **Open workspace** shows:

- overview and announcements,
- **Modules** in weeks/units,
- **Lectures** (text notes, slides/PDF links, panopto-style external links, optional video),
- **Readings** and **Activities** with optional completion marks,
- **Resources** (files and external links),
- course assessments.

Lecture/reading/activity completion is stored per student and feeds the week progress in course intelligence.

---

## 8. Assessment & Grading (App 07)

### Types
Problem sets, proofs, programming assignments, lab reports, projects, quizzes, midterms, final examinations and participation.

### Submitting
**Assignments** lists assessments for your courses. Open one to see instructions, points, deadline, rubric, allowed submission types (text, code, PDF, archive) and your submission history.

1. Write text/code in the editor and/or select files.
2. Click **Submit**. The system checks type, size (max 20 MB) and deadline.
3. Late work follows the assessment policy (blocked, allowed with penalty, manual review, or accepted). The penalty is applied and shown in the grade breakdown.
4. Timed **Examinations** (quizzes) have a countdown. The answers are submitted automatically when time expires; late state is shown on the submission.

### Automated and AI grading
- **Programming work:** sandbox runs hidden/public tests and computes a deterministic score, plus simple rubric heuristics (structure, readability, comments). Tests and breakdown are shown in the report.
- **Written work:** if a model is configured, the AI grader gives a score, per-criterion feedback and confidence; the result is marked **AI-assisted** and needs staff **finalization**. Without a model, written work waits for manual grading.
- **Manual grading:** a grader/administrator enters points per criterion and comments.

### Finalization, reviews and revisions
- An AI-assisted grade is **not final** until a staff member finalizes it.
- After finalization, grades can only change through **Request review** → staff accept/reject → revision creates a new grade version and keeps the old one in history.
- **Grades** shows each grade, its status (draft / AI-assisted / finalized), the breakdown, and revision history.
- **Feedback** collects per-criterion comments, overall feedback and general feedback notes.
- **Grading report** shows tests, rubric breakdown, AI vs. final state and review history.

Grades are independent. They are not official MIT grades and are not recorded in any external registry.

---

## 9. AI Faculty (App 08)

Six agents, each with a different job:

| Agent | Typical questions |
|-------|-------------------|
| Professor | Concepts, lecture explanations, proofs, “explain like I'm new” |
| Teaching Assistant | Problem-set hints, study strategies, worked examples |
| Grader | Rubric interpretation, what a score means |
| Laboratory Instructor | Environment setup, compilation errors, lab procedure |
| Academic Advisor | Degree requirements, planning, workload, which subject next |
| Examination Officer | Exam rules, timing policy, review procedure |

- Choose an agent and optionally a course. Ask a question.
- Replies show **sources cited** (lecture, reading, syllabus section). Ask follow-ups in the same conversation.
- The conversation list keeps past threads; you can start a new conversation.
- **Mode:** with an external model configured, the agent uses your course sources and the model; without one, it answers in **Offline knowledge-base mode** and says clearly that it cannot use a language model.
- AI output can be wrong. Check the cited source. Agents do not finalize grades or change official records.

---

## 10. Laboratory & Computing (App 09)

- Choose a lab exercise (Python, C, C++, RISC-V simulation) or use the free playground.
- Read the instructions and write code. Click **Run tests**.
- You see compile output, stdout, stderr, passed/failed tests, exit status, duration and a score.
- Previous attempts are listed.
- Code runs in a sandbox with CPU, memory, file-size and process limits and a timeout. Network access is not provided.
- If C/C++ or RISC-V tools are not installed on the host, the lab says so clearly; Python labs remain available.
- Submitting a lab report assessment is a separate step in Assignments.

---

## 11. Discussions & Office Hours (App 11)

**Discussions**
- Create a thread in a course (title, body).
- Reply, edit your own reply, accept an answer (staff or thread owner).
- Staff can hide a post.
- Staff can request an AI agent reply; the reply is clearly labelled as AI-generated.

**Office Hours**
- Browse published slots by course; each slot shows host, time, location/link and capacity.
- **Book** a slot; cancel a booking if plans change.
- Booked slots appear in your calendar.
- Ask the host a question with the booking notes.

---

## 12. Academic Records & Analytics (Apps 10, 12)

**Transcript**
- Shows completed records by term, units, grades, GPA (where numeric) and status, with origin labels (internal/transfer/external).
- Download **PDF** or JSON.
- **Semester reports**: generate a report for a term; it stores assessment averages, learning progress and submission counts at that moment.
- Learning outcomes and mastery records are stored per subject.

**Degree Progress** — short view of audit progress and outstanding requirements.

**Performance Analytics**
- Study time recorded (from study sessions and activity completion).
- Per-course assessment averages from **graded assessments only**.
- Topic mastery: computed only from graded evidence; weak topics are listed with recommendations.
- Advisor recommendations: suggested focus areas, workload warnings.

No analytics use ungraded or inferred values.

---

## 13. If something goes wrong

- **Page shows an error notice:** read the message; most are permission or validation errors (for example “deadline has passed”).
- **Session expires:** sign in again; your work is saved on submit.
- **Upload rejected:** check file type (PDF, PNG/JPG/GIF/WebP, TXT, MD, CSV, ZIP, common code and office files) and size (20 MB).
- **Grade looks wrong:** use **Request review** with an explanation rather than asking for a manual overwrite.
- **Need help from staff:** post in Discussions or book Office Hours.
