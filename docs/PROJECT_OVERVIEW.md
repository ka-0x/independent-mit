# Project Overview — Independent MIT v1.0

## 1. Purpose

Independent MIT is an integrated academic and learning management system for a person or small group who wants to follow a rigorous computer-science and engineering programme on their own. It brings twelve separate academic applications into one environment, with one login, shared data and clear separation between planning, learning, assessment, records and intelligence.

It is **independent**: not an MIT product, not an MIT degree, not official MIT grades. Sample academic data is a draft marked **UNVERIFIED — REQUIRES ACADEMIC REVIEW**.

## 2. Problem it solves

Independent learners usually spread their study across many disconnected tools: a spreadsheet timetable, a PDF syllabus, a notes app, a code runner, a static site, an AI chat. Results are inconsistent: plans ignore prerequisites, grades are not auditable, AI answers have no sources, study records disappear.

Independent MIT connects those activities:

- plans and audits use the **same** catalogue, curriculum and completion records;
- every grade has a workflow (auto / AI-assisted / manual → finalize → review → revision);
- AI agents answer from **course sources** and show citations;
- records distinguish internal work from transfer/external work;
- one calendar collects deadlines, classes, exams and office hours.

## 3. The twelve applications

| # | App | Backend app | Main data | Key workflows |
|---|-----|-------------|-----------|---------------|
| 01 | Class Planner | `class_planner` | `Timetable`, `TimetableEntry` | weekly grid, conflict detection, schedule generation, study sessions, ICS export |
| 02 | Degree Audit | `degree_audit` (service + views) | `AcademicRecord`, `DegreeRequirement`, `CurriculumVersion` | requirement evaluation, prerequisite check, progress %, transfer credit |
| 03 | Academic Planner | `academic_planner` | `AcademicPlan`, `PlanEntry`, `AcademicTerm` | multi-term plan, prerequisite order, unit checks, plan comparison |
| 04 | Course Catalog | `catalog`, `curriculum` | `Course`, `CourseVersion`, `Prerequisite`, `CourseOffering`, `ClassMeeting`, `Department` | search/filter/compare, registration, JSON import, version history |
| 05 | Academic Calendar | `calendar` | `CalendarEvent` (+ source events) | unified events, personal events, ICS import/export |
| 06 | Learning (LMS) | `learning` | `Enrolment`, `CourseModule`, `Lecture`, `Reading`, `LearningActivity`, `ActivityCompletion`, `Resource`, `CourseAnnouncement` | workspace, progress, uploads |
| 07 | Assessment & Grading | `assessment` | `Assessment`, `Rubric`, `RubricCriterion`, `Submission`, `SubmissionFile`, `AutomatedTestResult`, `Grade`, `GradeComponent`, `Feedback`, `GradeRevision`, `GradeReview`, `ExaminationSession` | submit, auto/AI/manual grading, finalize, review, timed exams, late policy |
| 08 | AI Faculty | `ai_faculty` | `AIAgent`, `AgentSession`, `AgentMessage`, `KnowledgeSource` | agent chat, knowledge-base retrieval, citations, offline mode |
| 09 | Laboratory | `laboratories` | `LabExercise`, `LabSubmission` | sandboxed run, tests, attempts, playground |
| 10 | Academic Records | `records` | `AcademicRecord`, `SemesterReport`, `LearningOutcome`, `MasteryRecord` | transcript JSON/PDF, semester snapshots, outcomes, mastery |
| 11 | Discussions & Office Hours | `discussions` | `DiscussionThread`, `DiscussionMessage`, `OfficeHourSlot`, `OfficeHourBooking` | boards, accepted answers, AI reply, booking |
| 12 | Course Intelligence | `intelligence` | `StudySession` (+ reads other apps) | analytics, workload, weak topics, recommendations |

Shared services: `identity` (users, roles, audit log, notifications), `curriculum` (programmes, versions, terms), calendar service, sandbox runner, AI provider client.

## 4. Stakeholders and roles

Student, Professor, Teaching Assistant, Grader, Lab Instructor, Advisor, Administrator. See `USER_ROLES_AND_PERMISSIONS.md`.

## 5. Scope of v1.0

In scope: all twelve applications; local-first operation; SQLite and PostgreSQL; offline AI mode and OpenAI-compatible provider; local sandbox with optional Docker; PDF transcript; JSON catalogue import; backup/restore scripts; Docker Compose files; documentation.

Out of scope for v1.0 (boundaries documented): full Moodle sync, Jupyter server management, video conferencing, real payment or accreditation, official MIT integration, multi-tenant organisations, real-time websockets.

## 6. Core principles

1. **Data honesty:** no invented grades, times, sources or verification. Unverified draft data is labelled.
2. **Traceability:** grades have versions; AI answers cite sources; records carry origin.
3. **One source of truth:** each item lives in one app and appears elsewhere by reference, not by copy.
4. **Local-first:** works fully on one machine with no external services.
5. **Calm interface:** accessible contrast, clear labels, no dark patterns.
6. **AI is assistive:** AI never finalizes grades or edits records.

## 7. Technology summary

Django 6 + Django REST Framework + SimpleJWT; React 19 + TypeScript + Vite 7; SQLite default or PostgreSQL by `DATABASE_URL`; reportlab for PDF; subprocess sandbox with rlimits; optional Docker sandbox; optional OpenAI-compatible model. Details in `TECHNOLOGY_DECISIONS.md`.
