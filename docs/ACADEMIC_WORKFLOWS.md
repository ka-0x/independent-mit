# Academic Workflows

## 1. Choose and register for a subject

1. Student opens **Course Catalog**, filters or searches, opens a subject.
2. Selects an offering (term, section, meeting times) and clicks **Register**.
3. Server checks: capacity, duplicate enrolment, prerequisites against completed records.
4. On success: `Enrolment` created; offering appears in **My Courses**; class meetings and assessment deadlines become visible in the calendar (projected, not copied).
5. Missing prerequisite: server rejects with a clear message unless staff override is allowed by the offering.

## 2. Plan a programme (Academic Planner)

1. Create a plan and select its term sequence.
2. Add a course code to a term. Server stores a `PlanEntry`.
3. `academic_planner` service evaluates the plan on read:
   - prerequisites satisfied by completed records or earlier planned terms;
   - duplicate subject in several terms;
   - course not in catalogue;
   - course not offered in that term (warning, not error);
   - units per term and overall.
4. Student may compare two plans and mark one active.
5. A plan is a plan: only **completed records** satisfy the Degree Audit.

## 3. Audit progress (Degree Audit)

1. Student adds records: subject, term, grade, units, origin (`internal`, `transfer`, `external`), notes.
2. `degree_audit` service loads the student's active curriculum version and evaluates each requirement.
3. Result per requirement: status (`satisfied`, `in_progress`, `outstanding`, `placeholder`), earned units, remaining units, outstanding course codes.
4. Output includes totals, prerequisite integrity warnings and the `UNVERIFIED` status of the curriculum version.
5. A staff member or the student may add internal records after completing a subject; origin makes their source explicit.

## 4. Build a timetable (Class Planner)

1. Create a timetable for a term.
2. Add entries from offerings/sections; the grid shows overlaps immediately.
3. Conflict detection compares day, start and end times (with a small buffer option if enabled in code).
4. **Generate schedules** enumerates combinations of offerings that have no conflict and returns ranked options.
5. Study sessions are added as separate personal entries and never count as meetings.
6. Export selected entries to the calendar or ICS.

## 5. Study in a course workspace (Learning)

1. Enrolled student opens the workspace.
2. Content is published by staff: modules → lectures, readings, activities, resources.
3. Student reads lectures and marks activities complete (`ActivityCompletion`).
4. Completion and study time feed Course Intelligence.
5. Announcements create notifications if the poster requests it.

## 6. Submit an assessment

1. Student opens the assignment: instructions, rubric, allowed types, deadline, late policy.
2. Submits text/code and/or files. Server validates:
   - extension in allow-list and size ≤ `MAX_UPLOAD_SIZE`;
   - submission type allowed;
   - deadline: on time, late allowed with penalty, manual-review or blocked;
   - timed exam: elapsed time computed server-side; answers accepted once; after expiry the submission is marked timed-out.
3. `Submission` and `SubmissionFile` records created. For programming/lab assignments the sandbox runs tests immediately (if execution enabled).

## 7. Grading workflow

```
Submission ──► Auto grading (tests + heuristics) ─┐
           ──► AI-assisted grading (model+rubic)   ├──► Grade (draft / ai_assisted)
           ──► Manual grading (grader input)      ─┘
                                                     │
                                              Staff finalizes
                                                     ▼
                                             Grade (finalized)
                                                     │
                       Student requests review ──────┘
                                │
                  accept ───────┴─────── reject
                    │                      │
        GradeRevision (old snapshot)    GradeReview(rejected)
        + new finalized Grade version
```

Rules in code and tests:
- Auto grading: tests score plus rubric heuristics for structure/readability/comments; zero score if compile fails; test breakdown stored.
- AI grading: requires configured provider; uses rubric and submission text; outputs points per criterion, total, feedback, confidence; saved with `ai_assisted=true`; never finalized automatically.
- Late penalty applied to total (percent), recorded in breakdown.
- Finalized grade: further edits only via accepted review, creating a **new** `Grade` revision and keeping the previous in `GradeRevision`.
- `GradeReview` stores requester, reason, decision, reviewer, resolution and new grade link.
- Every grade change writes an audit log entry.

## 8. Timed examination

1. Staff create an assessment of type quiz/midterm/final with `time_limit_minutes` and questions (as test cases or text prompts depending on data).
2. Student starts an exam session (`ExaminationSession`): start time stored server-side.
3. Student submits answers within the limit.
4. Server accepts one submission; if time limit passed before submission, status is marked and late rules apply. The timer is never trusted from the browser.

## 9. Ask AI Faculty

1. Student selects agent and optional course; sends message.
2. Server selects accessible `KnowledgeSource` rows (active, matching course or global, published).
3. Offline mode: keyword scoring selects top excerpts; answer assembled with citations and the note “Offline knowledge-base mode”.
4. Provider mode: retrieved excerpts plus system prompt sent to the OpenAI-compatible endpoint; reply and citations stored.
5. AI grade remains AI-assisted; AI does not finalize grades, edit records or create bookings.

## 10. Laboratory run

1. Student opens an exercise or the playground, edits starter code, runs tests.
2. Runner checks language availability (`python`, `c`, `cpp`, `riscv`).
3. Code is written to a temporary directory and executed with limits and timeout; output truncated at `LAB_MAX_OUTPUT_CHARS`.
4. Results stored in `LabSubmission`: passed flag, score, compile output, stdout/stderr, per-test results, duration, error.
5. Unavailable toolchains are reported as such, never simulated.

## 11. Discussions and office hours

- Thread creation → replies → accepted answer (marks thread resolved); staff can hide messages; staff can request an AI reply which is stored as a message with agent attribution and citations.
- Slot creation by staff; student books (capacity check, duplicate check); booking creates a calendar event; cancellation removes booking and its calendar projection.

## 12. Semester close and records

1. Student adds completed subject records (or staff enters them).
2. Student generates a **Semester Report** for a term: stores assessment average, learning progress, submission counts at that moment.
3. **Transcript** (JSON or PDF) lists completed records by term with origin labels and the independence disclaimer.
4. Mastery records and learning outcomes remain available to analytics and AI advisor.

## 13. Backup and restore

- `backup.sh` copies the SQLite database safely and media into a timestamped tar.gz with manifest and checksum.
- `restore.sh` verifies checksum, refuses if servers are running, keeps a safety copy of the current database, restores database and media.
- PostgreSQL users use `pg_dump`/`pg_restore` with `DATABASE_URL`.
