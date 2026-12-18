# Moodle Integration Boundary (not active in v1.0)

Independent MIT does not connect to Moodle in version 1.0. This folder documents the intended boundary so a later integration is clean and safe.

## Reserved configuration (already read into Django settings)

| Variable | Purpose |
|----------|---------|
| `MOODLE_BASE_URL` | Base URL of a Moodle installation, e.g. `https://moodle.example.org` |
| `MOODLE_TOKEN` | Web-services token for a dedicated Moodle service account |
| `MOODLE_COURSE_MAP` | Mapping of Independent MIT course codes to Moodle course ids, e.g. `6.101=12,6.102=13` |

None of these variables is required, and no code reads them for active behaviour in v1.0.

## Intended direction

Independent MIT remains the source of truth for:

- curriculum and degree audit records,
- grades and grade history (Moodle grades are imported as reference only, marked `external` origin),
- laboratory execution and AI agents.

A future connector would:

1. **Pull course content** from Moodle REST web services (`core_course_get_contents`, `mod_page_get_pages_by_courses`, etc.) into `learning` resources/readings with `source_label="Moodle"` and a `source_reference` pointing to the Moodle item.
2. **Pull deadlines** from Moodle assignments/quizzes as read-only calendar items (`source="moodle"`, `source_ref` = Moodle cmid) so they never duplicate internal assessments.
3. **Push nothing by default.** Grade export (if ever added) must be explicit, opt-in, and audited.
4. **Never copy Moodle quizzes into auto-graded assessments silently**; maintain the unverified label until reviewed.
5. Keep secrets server-side only; rate-limit requests; store the Moodle user id per student profile if needed.

## Why it is not in v1.0

Moodle sync needs an external server, credentials, data-mapping decisions and privacy review. Shipping a half-working sync would risk duplicate assessments and misleading grades. The catalogue JSON import and the REST API are the stable base for building this connector later.

## Files

This folder contains only this note. No executable Moodle client code is included in v1.0.
