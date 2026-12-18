# Data Import Format

Two JSON shapes are accepted by `seed_academic` (files in `academic_data/`) and by the admin endpoint `POST /api/catalog/import/` (catalogue only). All sample data is **UNVERIFIED — REQUIRES ACADEMIC REVIEW**.

## 1. Catalogue file (`academic_data/courses/sample-catalog.json`)

Top-level keys: `departments`, `courses` (or `subjects` for the import endpoint), `terms`, `offerings`.

### 1.1 Departments

```json
{ "code": "EECS", "name": "Electrical Engineering and Computer Science" }
```

### 1.2 Subjects / Courses

| Field | Type | Required | Notes |
|-------|------|----------|-------|
| `code` | string | yes | Unique subject code, e.g. `"6.101"` |
| `title` | string | yes | Subject title |
| `department` | string | no | Department code; created or looked up |
| `units` | number | yes | Total units, e.g. `12` |
| `lecture_hours` | number | no | Weekly lecture hours |
| `lab_hours` | number | no | Weekly lab hours |
| `description` | string | no | Short summary |
| `syllabus` | string or list | no | Topics; list items are joined with newlines by the importer |
| `objectives` | list of strings | no | Learning objectives |
| `prerequisites` | list of strings | no | Subject codes; edges created as `Prerequisite` rows (missing courses are reported) |
| `category` / `categories` | list of strings | no | Curriculum categories (e.g. `["mandatory"]`) |
| `source_label` | string | no | Where the draft came from, e.g. `"Independent draft"` |
| `source_reference` | string | **required when `verified: true`** | URL or citation |
| `licence` | string | no | Licence note |
| `verified` | boolean | no | Default `false`. Leave `false` until an academic reviewer confirms the entry |
| `verification_status` | string | no | Defaults to `UNVERIFIED — REQUIRES ACADEMIC REVIEW` |

Import validation errors are returned per entry, for example:

```json
{ "created": 0, "updated": 0, "errors": ["subjects[0]: source_reference is required for verified subjects"] }
```

### 1.3 Terms

```json
{ "code": "2027S", "name": "Spring 2027", "start_date": "2027-02-01", "end_date": "2027-05-21", "is_current": false }
```

Dates are ISO `YYYY-MM-DD`.

### 1.4 Offerings

```json
{
  "course": "6.101",
  "term": "2027S",
  "section": "1",
  "instructors": ["Prof. Demo"],
  "capacity": 30,
  "room": "Room 1",
  "notes": "",
  "meetings": [
    { "day_of_week": 0, "start_time": "10:00", "end_time": "11:30", "room": "Room 1", "kind": "lecture" },
    { "day_of_week": 2, "start_time": "14:00", "end_time": "16:00", "room": "Lab A", "kind": "lab" }
  ]
}
```

`day_of_week`: `0` = Monday … `6` = Sunday. Times are `HH:MM` (24-hour). `kind`: `lecture`, `lab`, `recitation`, `tutorial`.

## 2. Curriculum file (`academic_data/curricula/course-6-3.json`)

```json
{
  "programme": {
    "code": "6-3",
    "name": "Course 6-3: Computer Science and Engineering (Independent Programme)",
    "degree_type": "Independent programme — not an accredited degree",
    "description": "...",
    "source_reference": "Independent draft"
  },
  "version": {
    "version_code": "draft-2026",
    "effective_year": "2026",
    "notes": "Draft structure for review",
    "verification_status": "UNVERIFIED — REQUIRES ACADEMIC REVIEW",
    "is_active": true
  },
  "groups": [
    {
      "code": "CORE",
      "name": "Mandatory Major Requirements",
      "category": "mandatory",
      "min_units": 0,
      "description": "...",
      "sort_order": 1,
      "requirements": [
        {
          "code": "CORE-FOUND",
          "label": "Foundational computing subjects",
          "kind": "specific_courses",
          "target_course_codes": ["6.100A", "6.100B", "6.101", "6.102"],
          "min_units": 0,
          "min_count": 1,
          "rules": {},
          "sort_order": 1,
          "is_placeholder": false
        }
      ]
    }
  ]
}
```

### Requirement fields

| Field | Meaning |
|-------|---------|
| `code` | Unique code within the group |
| `label` | Student-facing description |
| `kind` | `specific_courses`, `course_set`, `elective_units`, `total_units`, `any_courses`, `placeholder` |
| `target_course_codes` | Codes used by `specific_courses` and `course_set`, and as the default allowed set for `elective_units` |
| `min_units` | Unit target for `elective_units` and `total_units` |
| `min_count` | Number of courses for `course_set` and `any_courses` |
| `rules` | Optional filters, e.g. `{"categories": ["institute"]}`, `{"exclude": ["6.100A"]}` |
| `is_placeholder` | `true` for draft requirements not yet defined; shown as placeholder in audits |
| `sort_order` | Display order |

### Groups

`category`: `mandatory`, `institute`, `restricted`, `free`, `supplementary`, `total`. The `CurriculumCourse` links are created for every code listed in `target_course_codes` of the group's requirements, using the group category.

### Version rule

Never change `version_code` content that students already use. Add a new version object with a new `version_code` and `is_active: true`; seeding deactivates other versions of the same programme.

## 3. Applying changes

```bash
cd backend
.venv/bin/python manage.py seed_academic            # idempotent upsert
.venv/bin/python manage.py seed_academic --reset-demo   # also resets demo user passwords
```

The seed command loads both files, creates missing departments/terms/offerings, updates existing ones (matched by code/natural keys), seeds demo course content (modules, lectures, readings, activities, assessments, rubrics, lab exercises, office hours, discussions, knowledge sources, agents) once, and creates demo accounts.

## 4. Assessment test cases (admin UI / API)

When creating an assessment, test cases are JSON: a list of objects, e.g.

```json
[
  { "name": "sample 1", "input": "3\n", "expected": "6\n", "points": 5, "hidden": false },
  { "name": "hidden 1", "input": "10\n", "expected": "55\n", "points": 10, "hidden": true }
]
```

`hidden: true` tests are not shown to students in the report; their pass/fail still counts in the score.

## 5. ICS import

`POST /api/calendar/import-ics/` accepts `{ "ics": "<VCALENDAR>..." }`. Supported fields: `SUMMARY` (title), `DTSTART`, `DTEND`, `DESCRIPTION`, `LOCATION`, `UID`. Imported events get `source="ics"` and a `source_ref` equal to the UID, so re-importing the same file does not duplicate them.
