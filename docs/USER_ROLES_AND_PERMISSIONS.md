# User Roles and Permissions

## 1. Roles

| Role code | Display name | Scope |
|-----------|--------------|-------|
| `student` | Student | Own learning data |
| `professor` | Professor | Courses they teach / all courses as staff |
| `teaching_assistant` | Teaching Assistant | Course content, discussions, grading |
| `grader` | Grader | Grading, finalization, reviews |
| `lab_instructor` | Lab Instructor | Laboratory exercises and submissions |
| `advisor` | Academic Advisor | Read student progress, recommendations |
| `administrator` | Administrator | Full platform administration |

A user can hold more than one staff role. `student` is assigned at registration; staff roles are assigned only by an administrator.

## 2. Access rules (enforced by the API)

### Students (and all authenticated users for own data)
- Read catalogue, offerings, terms, curriculum, programmes, departments.
- Read and write own academic records (with restriction: staff-graded internal records are not silently overwritten; see code), own plans, entries, timetables, study sessions, calendar events, notifications.
- Register in offerings; read own enrolments.
- Read published course content of enrolled courses (`/api/my-courses/`, workspace endpoint).
- Create/read own submissions; request reviews; read own grades, feedback, revisions.
- Use AI agents (own sessions only); read own lab submissions and run code.
- Create/read own discussion threads and office-hour bookings; read own analytics, transcript, reports.
- Update own profile and password.

### Staff (`professor`, `teaching_assistant`, `grader`, `lab_instructor`, `advisor`)
- Read submissions/grades for courses (full staff list access; professor/TA/grader can grade).
- Create/update course content: modules, lectures, readings, activities, resources, announcements.
- Create/update assessments and rubrics; create exams.
- Run auto/AI/manual grading, finalize grades, decide reviews (grader, professor, administrator; TA where permitted by role checks).
- Create office-hour slots, see bookings, trigger AI reply in discussions, hide posts.
- Lab instructor: manage lab exercises.
- Advisor: read analytics/audit context; administrative views as configured.
- Staff cannot change their own roles.

### Administrators
- Everything staff can do, plus:
- List/create/update users; activate/deactivate; assign/remove roles.
- Import catalogue JSON.
- Manage knowledge sources for AI agents.
- Read audit log.
- Access Django admin.

## 3. Object-level ownership

| Object | Rule |
|--------|------|
| StudentProfile, academic records, plans, timetables, study sessions | Owner or staff (read); write own |
| Submissions | Owner (create/read); staff for grading |
| Grades | Owner (read); staff (write via grading/finalize/review only) |
| GradeReview | Owner creates; staff decides |
| CalendarEvent | Owner; unified events are read-only projections |
| AgentSession / messages | Owner; staff cannot read other users' AI chats |
| LabSubmission | Owner; staff can read |
| OfficeHourBooking | Student owner or slot host/staff |
| KnowledgeSource | Read for agents from enrolled courses; write admin only |
| Discussion messages | Course students read/post; author edits own; staff hide/accept |

## 4. Role checks in code

- `apps/identity/permissions.py` (or equivalent): helpers such as `IsAdmin`, `IsStaffRole`, `is_staff_user(user)`, `is_admin_user(user)`.
- Viewsets filter querysets by `request.user` for student-owned objects and use serializer validation for cross-field rules (for example grade values, submission types, booking capacity).
- Tests `test_workflows.py` verify that a student cannot access admin endpoints, cannot grade, cannot be graded as staff, and that finalized grades require review for changes.

## 5. Seeded demo accounts

| Username | Password | Roles |
|----------|----------|-------|
| `student` | `StudentPass123!` | student |
| `faculty` | `FacultyPass123!` | professor, teaching_assistant, grader, lab_instructor, advisor |
| `admin` | `AdminPass123!` | administrator, professor, teaching_assistant, grader, lab_instructor, advisor |

Reset with `python manage.py seed_academic --reset-demo`. Change or disable demo accounts before any shared deployment.
