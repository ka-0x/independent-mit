# MIT Course Catalogue Synchronization

## Source

Independent MIT synchronizes public MIT course schedule data from Hydrant:

`https://hydrant.mit.edu/latest.json`

Hydrant is a SIPB project that merges MIT course information. Independent MIT stores normalized references, availability, sections and meeting times. It does not claim to be official MIT credit or official MIT course content.

## Command

Run a full synchronization:

```bash
python manage.py sync_mit_catalog
```

Run a non-persistent dry run:

```bash
python manage.py sync_mit_catalog --dry-run
```

Run a limited test synchronization:

```bash
python manage.py sync_mit_catalog --limit 50
```

## Data model

- `Course` is the academic subject.
- `CourseOffering` is the term-level availability for a course.
- `CourseSection` is a distinct section or meeting group belonging to an offering.
- `ClassMeeting` stores one meeting time and belongs to an offering and, when known, a section.
- `CatalogSyncRun` records synchronization status, term, counts and errors.
- `CatalogSyncLock` prevents overlapping synchronization jobs.

## Hydrant mapping

| Hydrant field | Independent MIT field |
|---|---|
| `number` | `Course.code`, `Course.external_id` |
| `course` | `Department.code` |
| `name` | `Course.title` |
| `description` | `Course.description` |
| `prereqs` | `Course.prerequisite_text` |
| `lectureUnits`, `labUnits`, `preparationUnits` | `Course.units` (when all are valid numbers) |
| `isVariableUnits` | Marks `Course.units_status` as `variable`; does not store zero units |
| `url` | `Course.external_url` |
| `inCharge` | `CourseOffering.instructor_name` |
| `virtualStatus` | `CourseOffering.modality` |
| `tba` | `CourseOffering.notes` |
| `termInfo.urlName` | `AcademicTerm.code` |
| `termInfo.startDate`, `termInfo.endDate` | `AcademicTerm.start_date`, `end_date` |
| `lectureSections`, `recitationSections`, `labSections`, `designSections` | `CourseSection` and `ClassMeeting` records |
| `*RawSections` | `CourseSection.external_key` and `raw_schedule` |

## Section handling

Hydrant does not provide stable registrar section numbers. Each array entry in a section group is a distinct meeting group. Independent MIT identifies these groups by their kind, array position and raw schedule string. It does not invent registrar section numbers.

## Safety properties

- Each course import runs in its own transaction.
- Failed course imports do not leave partial offerings, sections or meetings.
- Incomplete or empty upstream responses stop synchronization.
- Existing historical offerings are preserved.
- Existing meetings are updated or created, not deleted.
- Dry runs create no persistent database changes.
- Limited runs do not change global current-term state.
- Synchronization counts distinguish created, updated, unchanged, skipped and failed records.
