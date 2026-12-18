# Academic Data (Draft — UNVERIFIED)

This folder holds the sample academic data used by `python manage.py seed_academic` and by the admin catalogue import.

| File | Content |
|------|---------|
| `courses/sample-catalog.json` | Departments, subjects, prerequisites, terms, offerings and meeting times |
| `curricula/course-6-3.json` | Programme 6-3, curriculum version `draft-2026`, requirement groups and requirements |

**All content is original draft material marked `UNVERIFIED — REQUIRES ACADEMIC REVIEW`.** It is not official MIT curriculum data, and summaries are written independently. Before treating any entry as authoritative, an academic reviewer must check it against official sources and record a source reference and verified status.

## Editing

1. Change the JSON (see `docs/DATA_IMPORT_FORMAT.md` for the format).
2. Validate your edit: `python3 -m json.tool courses/sample-catalog.json > /dev/null`.
3. Apply: `cd backend && .venv/bin/python manage.py seed_academic`.
4. For requirement changes, create a **new** `version_code`; do not edit a version students already use.

## Notes

- Course codes, titles and requirement labels are plausible drafts for a computer science and engineering programme. They are not verified against any catalogue.
- Placeholder requirements (for example `GIR-HASS`) are labelled as placeholders in the audit.
- The seeded demo courses (`6.100A`, `6.100B`, `6.101`, `6.102`, `6.1200`, `6.1210`, `6.1220`, `6.1400`, `6.1800`, `6.1910`, `6.3900`, `6.4110`, `18.06`, `8.01`) exist to exercise every application: prerequisites, electives, labs, assignments and the planner.
