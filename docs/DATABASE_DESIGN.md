# Database Design

Database: SQLite by default (`backend/db.sqlite3`) or PostgreSQL via `DATABASE_URL`. All tables are created by Django migrations in `backend/apps/*/migrations/`. The custom user model is `identity.User`.

Conventions: `BigAutoField` primary keys; UTC timestamps; every academic/sample row that is draft material carries `verification_status` or is linked to a version/offering that does; JSON fields are used only for flexible rule/test/citation payloads.

## 1. Identity (`identity`)

| Model | Purpose | Key fields / relations |
|-------|---------|------------------------|
| `User` | Account (custom `AbstractUser`) | `username`, `email`, `first_name`, `last_name`, `is_active`, `is_staff`; M2M `roles` → `Role` |
| `Role` | Role definition | `code` (student, professor, teaching_assistant, grader, lab_instructor, advisor, administrator), `name`, `description` |
| `StudentProfile` | Student academic identity | OneToOne `user`; `student_number`, `programme` → `AcademicProgramme`, `curriculum_version` → `CurriculumVersion` FK; `entry_term` → `AcademicTerm`; advisor notes |
| `Notification` | In-app notification | `user`, `title`, `body`, `kind`, `link`, `is_read`, `created_at` |
| `AuditLog` | Security/grade/record trail | `actor`, `action`, `object_type`, `object_id`, `summary`, `metadata` (JSON), `created_at` |

## 2. Curriculum (`curriculum`)

| Model | Purpose | Key fields |
|-------|---------|-----------|
| `Department` | Academic unit | `code`, `name` |
| `AcademicProgramme` | Degree programme (e.g. 6-3) | `code`, `name`, `degree_type`, `description`, `source_reference` |
| `CurriculumVersion` | Versioned requirements | `programme` FK, `version_code`, `effective_year`, `notes`, `verification_status`, `is_active`; unique (`programme`, `version_code`) |
| `RequirementGroup` | Category bucket | `curriculum_version` FK, `code`, `name`, `category` (mandatory, institute, restricted, free, supplementary, total), `min_units`, `description`, `sort_order` |
| `DegreeRequirement` | Rule inside a group | `group` FK, `code`, `label`, `kind`, `target_course_codes` JSON, `min_units`, `min_count`, `rules` JSON, `is_placeholder`, `sort_order` |
| `AcademicTerm` | Term | `code` (`2027S`), `name`, `start_date`, `end_date`, `is_current` |

## 3. Catalog (`catalog`)

| Model | Purpose | Key fields |
|-------|---------|-----------|
| `Course` | Subject | `code` unique, `title`, `department` FK, `units`, `lecture_hours`, `lab_hours`, `description`, `syllabus`, `objectives` JSON, `source_label`, `source_reference`, `licence`, `verified`, `verification_status`, `curriculum_categories` JSON, current version link |
| `CourseVersion` | History of catalogue entries | `course` FK, `version_label`, `change_note`, snapshot fields, `effective_from`, `is_current` |
| `Prerequisite` | Dependency | `course` FK, `prerequisite_course` FK, `min_grade`, `concurrent_allowed`, `note`; unique pair |
| `CourseOffering` | Section in a term | `course` FK, `term` FK, `section`, `instructors` M2M/JSON text, `capacity`, `room`, `notes`, `is_published` |
| `ClassMeeting` | Weekly meeting pattern | `offering` FK, `day_of_week`, `start_time`, `end_time`, `room`, `kind` (lecture, lab, recitation, tutorial) |
| `CurriculumCourse` | Course in a curriculum version | `curriculum_version` FK, `course` FK, `category`, `is_required`; unique (`curriculum_version`, `course`) |

## 4. Academic Records (`records`)

| Model | Purpose | Key fields |
|-------|---------|-----------|
| `AcademicRecord` | Completed or in-progress subject record | `student` FK, `course` FK, `term` FK, `grade`, `numeric_grade`, `units`, `status` (completed, in_progress, withdrawn), `origin` (internal, transfer, external), `source_reference`, `verification_status`, `notes`, `created_at` |
| `SemesterReport` | Term snapshot | `student` FK, `term` FK, `assessment_average`, `learning_progress` JSON, `submissions_count`, `generated_at` |
| `LearningOutcome` | Outcome statements | `course` FK, `code`, `description`, `sort_order` |
| `MasteryRecord` | Outcome mastery | `student` FK, `outcome` FK, `score`, `evidence_count`, `is_weak`, `updated_at` |

## 5. Academic Planner (`academic_planner`)

| Model | Purpose | Key fields |
|-------|---------|-----------|
| `AcademicPlan` | Named multi-term plan | `student` FK, `name`, `notes`, `is_active`, `created_at` |
| `PlanEntry` | Subject placed in a term | `plan` FK, `term` FK, `course` FK, `course_code` (when unknown), `is_planned`, `notes`; unique (`plan`, `term`, `course`) |

Validation results are computed on read (no stored validation state).

## 6. Class Planner (`class_planner`)

| Model | Purpose | Key fields |
|-------|---------|-----------|
| `Timetable` | Per-term timetable | `student` FK, `term` FK, `name`, `is_active` |
| `TimetableEntry` | Meeting or personal study time | `timetable` FK, `offering` FK nullable, `kind` (class, study), `day_of_week`, `start_time`, `end_time`, `room`, `title`, `color` |

## 7. Calendar (`calendar`)

| Model | Purpose | Key fields |
|-------|---------|-----------|
| `CalendarEvent` | Personal/stored event | `user` FK, `title`, `description`, `start`, `end`, `all_day`, `kind` (personal, deadline, class, exam, office_hour, milestone, reminder), `location`, `course` FK nullable, `source` (manual, ics, system), `source_ref`, `created_at` |

Unified events are projections from meetings, assessments, office hours and milestones combined with `CalendarEvent` rows.

## 8. Learning (`learning`)

| Model | Purpose | Key fields |
|-------|---------|-----------|
| `Enrolment` | Student in offering | `student` FK, `offering` FK, `status` (active, completed, dropped), `registered_at`; unique (`student`, `offering`) |
| `CourseModule` | Week/unit | `course` FK, `title`, `week`, `description`, `sort_order`, `is_published` |
| `Lecture` | Lecture item | `course` FK, `module` FK nullable, `title`, `order`, `summary`, `notes`, `video_url`, `slides_url`, `pdf_url`, `is_published` |
| `Reading` | Reading item | `course` FK, `module` FK nullable, `title`, `kind`, `reference`, `notes`, `order`, `is_published` |
| `LearningActivity` | Activity | `course` FK, `module` FK nullable, `title`, `description`, `kind`, `order`, `is_published` |
| `ActivityCompletion` | Progress | `activity` FK, `student` FK, `completed_at`; unique pair |
| `Resource` | File or link | `course` FK, `title`, `kind` (file, link), `file`, `url`, `notes`, `is_published` |
| `CourseAnnouncement` | Announcement | `course` FK, `author` FK, `title`, `body`, `is_published`, `created_at` |

## 9. Assessment (`assessment`)

| Model | Purpose | Key fields |
|-------|---------|-----------|
| `Rubric` | Grading criteria set | `course` FK, `title`, `description` |
| `RubricCriterion` | One criterion | `rubric` FK, `name`, `description`, `max_points`, `sort_order` |
| `Assessment` | Assignment/exam | `course` FK, `offering` FK nullable, `title`, `type`, `description`, `instructions`, `max_points`, `deadline`, `late_policy`, `late_penalty_percent`, `allowed_submission_types` JSON, `rubric` FK, `test_cases` JSON, `time_limit_minutes`, `is_published`, `allow_file_upload`, `created_by` |
| `Submission` | Student answer | `assessment` FK, `student` FK, `text_answer`, `code`, `submitted_at`, `is_late`, `status` (submitted, graded, timed_out, ...), `attempt_number`, `exam_session` FK nullable; ordering/latest logic |
| `SubmissionFile` | Uploaded file | `submission` FK, `file`, `original_name`, `size`, `content_type`, `uploaded_at` |
| `AutomatedTestResult` | Per-test outcome | `submission` FK, `test_name`, `passed`, `is_hidden`, `output`, `expected`, `points` |
| `Grade` | Grade version | `submission` FK, `score`, `max_points`, `percentage`, `letter`, `status` (draft, ai_assisted, finalized), `is_ai_assisted`, `is_finalized`, `late_penalty_applied`, `breakdown` JSON, `overall_feedback`, `graded_by` FK nullable, `finalized_by` FK nullable, `finalized_at`, `version`, `tests_passed`, `tests_total` |
| `GradeComponent` | Criterion score | `grade` FK, `criterion` FK nullable, `criterion_name`, `points`, `max_points`, `comment` |
| `Feedback` | Student-facing note | `submission` FK / `grade` FK, `author` FK, `body`, `is_private`, `created_at` |
| `GradeRevision` | Immutable snapshot | `grade` FK, `previous_score`, `new_score`, `reason`, `changed_by`, `created_at` |
| `GradeReview` | Review request | `grade` FK, `submission` FK, `requested_by` FK, `reason`, `status` (pending, accepted, rejected), `reviewed_by`, `resolution`, `revised_grade` FK nullable, `created_at`, `resolved_at` |
| `ExaminationSession` | Timed exam attempt | `assessment` FK, `student` FK, `started_at`, `expires_at`, `submitted_at`, `is_submitted`, `timed_out` |

## 10. AI Faculty (`ai_faculty`)

| Model | Purpose | Key fields |
|-------|---------|-----------|
| `AIAgent` | Agent definition | `code`, `name`, `title`, `description`, `system_prompt`, `scope` (course/general), `is_active`, `sort_order` |
| `AgentSession` | Conversation | `user` FK, `agent` FK, `course` FK nullable, `title`, `created_at`, `updated_at` |
| `AgentMessage` | Message | `session` FK, `role` (user/assistant), `content`, `citations` JSON, `mode` (offline/provider), `model`, `created_at` |
| `KnowledgeSource` | Course knowledge | `course` FK nullable, `title`, `source_type`, `url`, `file`, `content`/`excerpt`, `priority`, `is_active`, `verification_status`, `created_by` |

## 11. Laboratory (`laboratories`)

| Model | Purpose | Key fields |
|-------|---------|-----------|
| `LabExercise` | Lab task | `course` FK nullable, `title`, `language` (python, c, cpp, riscv), `description`, `instructions`, `starter_code`, `tests` JSON, `timeout_seconds`, `points`, `is_published`, `sort_order` |
| `LabSubmission` | Run record | `exercise` FK nullable, `student` FK, `language`, `code`, `passed`, `score`, `compile_output`, `stdout`, `stderr`, `test_results` JSON, `duration_ms`, `error`, `created_at` |

## 12. Discussions & Office Hours (`discussions`)

| Model | Purpose | Key fields |
|-------|---------|-----------|
| `DiscussionThread` | Question | `course` FK, `author` FK, `title`, `body`, `is_resolved`, `is_pinned`, `created_at` |
| `DiscussionMessage` | Reply | `thread` FK, `author` FK nullable (null for AI), `agent` FK nullable, `body`, `is_ai_generated`, `citations` JSON, `is_accepted`, `is_hidden`, `created_at` |
| `OfficeHourSlot` | Available time | `course` FK, `host` FK, `start`, `end`, `location`, `capacity`, `notes`, `is_published` |
| `OfficeHourBooking` | Student booking | `slot` FK, `student` FK, `question`, `status` (booked, cancelled), `created_at`; unique active booking per student/slot |

## 13. Intelligence (`intelligence`)

| Model | Purpose | Key fields |
|-------|---------|-----------|
| `StudySession` | Study time log | `student` FK, `course` FK nullable, `start`, `end`, `minutes`, `note`, `created_at` |

Analytics, mastery and recommendations are computed from grades (`Grade` finalized/graded), `AcademicRecord`, `StudySession`, `ActivityCompletion`, `Submission` and `MasteryRecord`.

## 14. Integrity and deletion rules

- Grades and revisions are append-only in practice: finalized `Grade` rows are not deleted by application code; reviews create a new version.
- Deleting a user cascades to own data (plans, sessions, bookings); academic records of others are untouched.
- Seeding uses `update_or_create` and is safe to repeat.
- Migrations are committed; the database file itself is not part of the repository or release archive.
