# Academic Requirements Model

## 1. Honesty statement

The curriculum and catalogue shipped with version 1.0 (`academic_data/`) are **original draft material**, not official MIT documents. Every record carries the status **UNVERIFIED — REQUIRES ACADEMIC REVIEW**. The platform never presents an independent grade as an official MIT grade.

## 2. Programme structure

The sample programme is **Course 6-3: Computer Science and Engineering (Independent Programme)**, curriculum version `draft-2026`.

The model is general: a programme has one or more curriculum versions; a version has requirement groups; a group has requirements. Students are assigned a version and the audit always evaluates against that version.

### Requirement groups (categories)

- `mandatory` — Mandatory Major Requirement
- `institute` — Institute-Wide Requirement
- `restricted` — Restricted Elective
- `free` — Free Elective / Unrestricted Units
- `supplementary` — Supplementary Subject
- `total` — Total Units

### Requirement kinds (`DegreeRequirement.kind`)

| Kind | Meaning | Key fields |
|------|---------|-----------|
| `specific_courses` | Complete each listed subject | `target_course_codes` |
| `course_set` | Complete at least N subjects from a list | `target_course_codes`, `min_count` |
| `elective_units` | Earn at least U units from a category/list | `min_units`, `rules` |
| `total_units` | Earn at least U units overall | `min_units` |
| `any_courses` | Complete at least N subjects (any) | `min_count` |
| `placeholder` | Draft requirement not yet specified | labelled `is_placeholder` |

`rules` carries optional filters, for example `{"categories": ["institute"]}` or `{"exclude": ["6.100A"]}`. Course codes listed in `target_course_codes` belong to the group category through `CurriculumCourse`.

## 3. Draft Course 6-3 (version `draft-2026`)

| Requirement | Category | Kind | Target |
|-------------|----------|------|--------|
| CORE-FOUND | Mandatory major | specific_courses | 6.100A, 6.100B, 6.101, 6.102 |
| CORE-ALG | Mandatory major | specific_courses | 6.1200 or 6.1210 (restricted electives list; see data file) |
| CORE-ARCH | Mandatory major | specific_courses | 6.1910 |
| CORE-PROG | Mandatory major | course_set | advanced programme subjects (see data file) |
| GIR-MATH-SCI | Institute-wide | elective_units ≥ 24 | mathematics and science subjects |
| GIR-HASS | Institute-wide | elective_units ≥ 24 (placeholder list) | institute HASS subjects (draft) |
| RESTR-UNITS | Restricted electives | elective_units ≥ 18 | restricted elective list |
| FREE-UNITS | Free electives | elective_units ≥ 12 | any subject |
| SUPP-ECON / SUPP-FIN | Supplementary | elective_units ≥ 12 / ≥ 9 | supplementary lists |
| TOTAL-UNITS | Total | total_units ≥ 90 | all completed units |

Units are counted only from **completed** records marked passed (a passing grade or explicit pass). In-progress registrations are reported separately and do not satisfy requirements. The exact draft values live in `academic_data/curricula/course-6-3.json`, which is the authoritative source for this version.

**Placeholders:** `GIR-HASS` is a placeholder for a full HASS distribution that the reviewer must define. It is labelled as a placeholder in the audit result and must not be read as a real requirement list.

## 4. Grade language

Grades are stored as strings (for example `A`, `B+`, `P`, `CR`, `NP`) with optional numeric value. The audit accepts configurable passing grades (`PASSING_GRADES` in the degree-audit service; default includes A–D variants and P/CR). GPA uses numeric values where supplied; non-numeric grades are excluded and this is stated.

An assessment grade (0–max points, percentage) is separate from a final subject record grade. Assessment grades feed mastery and analytics; final subject grades are entered as academic records (internal origin after completion, or transfer/external).

## 5. Prerequisites

- Prerequisites are directed pairs of subjects with optional minimum grade and "concurrent allowed" flag.
- Catalog and planner check prerequisite satisfaction against completed records and planned earlier terms.
- The Degree Audit flags completed subjects whose prerequisites are not satisfied among completed records.
- A missing prerequisite blocks registration unless the offering allows override (staff) — the UI shows a warning and the server enforces the rule.

## 6. Curriculum change policy

1. Never edit a version in use. Add a new version to the JSON file and re-run seeding.
2. Activate the new version for new students; existing records keep the version they were audited under.
3. Record an academic reviewer's name or reference before setting `verified: true` on any subject.

## 7. Non-goals in v1.0

- No claim of equivalence or transfer recognition by any institution.
- No official MIT subject descriptions or syllabi copied verbatim; summaries are original drafts.
- No automated award of a degree; the audit is an advising aid.
