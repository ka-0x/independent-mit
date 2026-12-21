"""Synchronize the MIT course catalogue from the public Hydrant dataset."""

import json
import re
import uuid
import urllib.parse
import urllib.request
from datetime import datetime, time, timezone
from decimal import Decimal, InvalidOperation

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone as django_timezone

from apps.catalog.models import (
    CatalogSyncLock,
    CatalogSyncRun,
    ClassMeeting,
    Course,
    CourseOffering,
    CourseSection,
    CourseVersion,
    Prerequisite,
)
from apps.catalog.snapshot import course_snapshot, normalize_snapshot_value
from apps.curriculum.models import AcademicTerm, Department

SOURCE_URL = "https://hydrant.mit.edu/latest.json"
MAX_BYTES = 25 * 1024 * 1024
TRUSTED_HOSTS = {"hydrant.mit.edu", "localhost", "127.0.0.1"}
LOCK_NAME = "catalog_sync"
LOCK_TIMEOUT_MINUTES = 60

DEPARTMENT_NAMES = {
    "1": "Civil and Environmental Engineering",
    "2": "Mechanical Engineering",
    "3": "Materials Science and Engineering",
    "4": "Architecture",
    "5": "Chemistry",
    "6": "Electrical Engineering and Computer Science",
    "7": "Biology",
    "8": "Physics",
    "9": "Brain and Cognitive Sciences",
    "10": "Chemical Engineering",
    "11": "Urban Studies and Planning",
    "12": "Earth, Atmospheric and Planetary Sciences",
    "14": "Economics",
    "15": "Management",
    "16": "Aeronautics and Astronautics",
    "17": "Political Science",
    "18": "Mathematics",
    "20": "Biological Engineering",
    "21": "Humanities, Arts, and Social Sciences",
    "22": "Nuclear Science and Engineering",
    "24": "Linguistics and Philosophy",
}

HYDRANT_FIELDS = (
    "title",
    "description",
    "units",
    "units_status",
    "prerequisite_text",
    "external_url",
)

SECTION_KIND_MAP = {
    "lecture": CourseSection.Kind.LECTURE,
    "recitation": CourseSection.Kind.RECITATION,
    "lab": CourseSection.Kind.LAB,
    "design": CourseSection.Kind.DESIGN,
}

MEETING_KIND_MAP = {
    "lecture": ClassMeeting.Kind.LECTURE,
    "recitation": ClassMeeting.Kind.RECITATION,
    "lab": ClassMeeting.Kind.LAB,
    "design": ClassMeeting.Kind.OTHER,
}

_MISSING = object()


class CourseImportError(Exception):
    def __init__(self, stage, message, counts_delta=None):
        super().__init__(message)
        self.stage = stage
        self.counts_delta = counts_delta


def _validate_url(url):
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme not in ("http", "https"):
        raise CommandError("Source URL must use http or https.")
    if parsed.hostname not in TRUSTED_HOSTS:
        raise CommandError(f"Source host is not trusted: {parsed.hostname}")
    if parsed.scheme == "http" and parsed.hostname not in ("localhost", "127.0.0.1"):
        raise CommandError("Non-local source URLs must use https.")
    return parsed


class _ValidatingRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _validate_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch_json(url):
    _validate_url(url)
    request = urllib.request.Request(url, headers={"User-Agent": "Independent-MIT/1.0 catalog sync"})
    opener = urllib.request.build_opener(_ValidatingRedirectHandler)
    try:
        with opener.open(request, timeout=60) as response:
            final_url = response.geturl()
            _validate_url(final_url)
            content_type = response.headers.get("Content-Type", "")
            if content_type and "json" not in content_type.lower():
                raise CommandError(f"Hydrant response content type is not JSON: {content_type}")
            data = response.read(MAX_BYTES + 1)
    except CommandError:
        raise
    except Exception as exc:
        raise CommandError(f"Unable to fetch Hydrant data: {exc}") from exc
    if len(data) > MAX_BYTES:
        raise CommandError("Hydrant response is larger than the configured safety limit.")
    if not data:
        raise CommandError("Hydrant response is empty.")
    try:
        return json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CommandError(f"Hydrant response is not valid JSON: {exc}") from exc


def validate_payload(payload):
    if not isinstance(payload, dict):
        raise CommandError("Hydrant payload must be a JSON object.")
    if "classes" not in payload or "termInfo" not in payload:
        raise CommandError("Hydrant payload does not have the expected structure.")
    if not isinstance(payload["classes"], dict):
        raise CommandError("Hydrant 'classes' field must be an object.")
    if not isinstance(payload["termInfo"], dict):
        raise CommandError("Hydrant 'termInfo' field must be an object.")
    if not payload["classes"]:
        raise CommandError("Hydrant payload contains no classes; refusing to synchronize an empty catalogue.")


def parse_term_info(term_info):
    if not isinstance(term_info, dict):
        raise CommandError("Hydrant term information is missing.")
    url_name = term_info.get("urlName")
    if not isinstance(url_name, str) or not url_name:
        raise CommandError("Hydrant term code is missing.")
    first = url_name[:1].lower()
    kind_map = {"f": ("fall", "F"), "i": ("iap", "I"), "s": ("spring", "S"), "m": ("summer", "X")}
    if first not in kind_map:
        raise CommandError(f"Unsupported Hydrant term code: {url_name!r}")
    kind, suffix = kind_map[first]
    try:
        year = 2000 + int(url_name[1:])
    except (TypeError, ValueError) as exc:
        raise CommandError(f"Unsupported Hydrant term code: {url_name!r}") from exc
    try:
        start_date = datetime.fromisoformat(term_info["startDate"]).date()
        end_date = datetime.fromisoformat(term_info["endDate"]).date()
    except (KeyError, TypeError, ValueError) as exc:
        raise CommandError(f"Hydrant term dates are invalid: {exc}") from exc
    code = f"{year}{suffix}"
    return code, kind, start_date, end_date


def slot_to_time(slot_index):
    try:
        index = int(slot_index)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid Hydrant slot index: {slot_index!r}") from exc
    day_of_week = index // 34
    if day_of_week < 0 or day_of_week > 6:
        raise ValueError(f"Hydrant slot index outside the week: {slot_index!r}")
    minutes = 6 * 60 + (index % 34) * 30
    return day_of_week, time(hour=minutes // 60, minute=minutes % 60)


def _decimal_or_none(value):
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None


def _parse_units(item):
    is_variable = bool(item.get("isVariableUnits"))
    raw_values = [
        item.get("lectureUnits", _MISSING),
        item.get("labUnits", _MISSING),
        item.get("preparationUnits", _MISSING),
    ]
    normalized = []
    invalid = False
    for raw in raw_values:
        if raw is _MISSING or raw is None:
            normalized.append(None)
            continue
        parsed = _decimal_or_none(raw)
        if parsed is None:
            invalid = True
            normalized.append(None)
        else:
            normalized.append(parsed)
    if invalid:
        return None, "invalid"
    if is_variable:
        return None, "variable"
    if all(value is None for value in normalized):
        return None, "missing"
    if any(value is None for value in normalized):
        return None, "missing"
    total = sum(normalized, Decimal("0"))
    return total, "known"


def _parse_prerequisite_codes(text):
    text = (text or "").strip()
    if not text:
        return [], True
    lowered = text.lower()
    if lowered in {"none", "n/a", "no prerequisites", "none."}:
        return [], True
    if any(marker in lowered for marker in (" or ", "permission", "consent", "(", ")", " and/or ")):
        return [], False
    tokens = [token.strip() for token in re.split(r"[,;&]+|\band\b", text) if token.strip()]
    if not tokens:
        return [], False
    codes = []
    for token in tokens:
        if not re.fullmatch(r"[0-9A-Za-z][0-9A-Za-z.\-]*", token):
            return [], False
        codes.append(token)
    return codes, True


def _new_counts():
    return {
        "courses": {"fetched": 0, "validated": 0, "created": 0, "updated": 0, "unchanged": 0, "skipped": 0, "failed": 0, "rolled_back": 0},
        "offerings": {"fetched": 0, "validated": 0, "created": 0, "updated": 0, "unchanged": 0, "skipped": 0, "failed": 0, "rolled_back": 0},
        "sections": {"fetched": 0, "validated": 0, "created": 0, "updated": 0, "unchanged": 0, "skipped": 0, "failed": 0, "rolled_back": 0},
        "meetings": {"fetched": 0, "validated": 0, "created": 0, "updated": 0, "unchanged": 0, "skipped": 0, "failed": 0, "rolled_back": 0},
    }


def _merge_counts(target, source):
    for category in target:
        for key in target[category]:
            target[category][key] += source[category].get(key, 0)


def _validate_category_accounting(category_counts, category_name):
    """Strictly validate that fetched equals the sum of all outcomes."""
    rolled_back = category_counts.get("rolled_back", 0)
    total = (
        category_counts["created"]
        + category_counts["updated"]
        + category_counts["unchanged"]
        + category_counts["skipped"]
        + category_counts["failed"]
        + rolled_back
    )
    if total != category_counts["fetched"]:
        raise CommandError(
            f"Catalogue sync accounting inconsistency for {category_name}: "
            f"fetched={category_counts['fetched']}, created={category_counts['created']}, "
            f"updated={category_counts['updated']}, unchanged={category_counts['unchanged']}, "
            f"skipped={category_counts['skipped']}, failed={category_counts['failed']}, "
            f"rolled_back={rolled_back} (sum={total})"
        )


def _safe_external_id(item):
    if isinstance(item, dict):
        return str(item.get("number") or item.get("course") or "?")
    return "?"


def import_class(item, term, now, counters=None, observed=None, diagnostics=None):
    delta = _new_counts()
    course_stats = delta["courses"]
    offering_stats = delta["offerings"]
    section_stats = delta["sections"]
    meeting_stats = delta["meetings"]
    course_stats["fetched"] += 1
    observed = observed or {"sections": set(), "meetings": set()}

    try:
        if not isinstance(item, dict):
            course_stats["skipped"] += 1
            if diagnostics is not None:
                diagnostics.append({"stage": "validation", "subject": _safe_external_id(item), "category": "Skipped", "message": "Class entry is not an object."})
            exc = CourseImportError("validation", "Hydrant class entry is not an object.", delta)
            raise exc

        code = str(item.get("number") or "").strip()
        name = str(item.get("name") or "").strip()
        course_code = str(item.get("course") or "").strip()
        if not code or not name:
            course_stats["skipped"] += 1
            if diagnostics is not None:
                diagnostics.append({"stage": "validation", "subject": _safe_external_id(item), "category": "Skipped", "message": f"Missing number or name ({item.get('number', '?')!r})."})
            exc = CourseImportError("validation", f"Hydrant class {item.get('number', '?')!r} is missing a number or name.", delta)
            raise exc
        course_stats["validated"] += 1

        prefix = course_code or code.split(".", 1)[0]
        department, _ = Department.objects.get_or_create(
            code=prefix[:12],
            defaults={"name": DEPARTMENT_NAMES.get(prefix, f"Department {prefix}")},
        )

        units, units_status = _parse_units(item)
        hydrant_values = {
            "title": name,
            "description": str(item.get("description") or "").strip(),
            "units": units,
            "units_status": units_status,
            "prerequisite_text": str(item.get("prereqs") or "").strip(),
            "external_url": str(item.get("url") or "").strip(),
        }

        course = Course.objects.filter(code=code).first()
        if course is None:
            course = Course.objects.filter(external_source="hydrant", external_id=code).first()

        hydrant_managed = False
        protected = False
        if course is not None:
            hydrant_managed = (
                course.external_source == "hydrant"
                and course.content_origin == "mit_public"
                and not course.is_verified
            )
            protected = not hydrant_managed

        before_snapshot = course_snapshot(course) if course is not None else None
        tracked_fields = [
            "title",
            "description",
            "units",
            "units_status",
            "prerequisite_text",
            "external_url",
            "external_source",
            "external_id",
            "department_id",
            "source_reference",
            "licence",
            "content_origin",
        ]
        before_values = {field: getattr(course, field) for field in tracked_fields} if course is not None else None

        prereq_codes, prereq_verified = _parse_prerequisite_codes(hydrant_values["prerequisite_text"])

        if course is None:
            course = Course.objects.create(
                code=code,
                department=department,
                title=hydrant_values["title"],
                description=hydrant_values["description"],
                units=hydrant_values["units"],
                units_status=hydrant_values["units_status"],
                prerequisite_text=hydrant_values["prerequisite_text"],
                source_reference="Hydrant (SIPB) MIT course data; upstream FireRoad/MIT catalog; retrieved from https://hydrant.mit.edu/latest.json",
                licence="Upstream MIT/Hydrant terms apply; Independent MIT stores normalized references and availability, not official MIT credit.",
                content_origin="mit_public",
                prerequisites_verified=prereq_verified and all(Course.objects.filter(code=pc).exists() for pc in prereq_codes),
                external_source="hydrant",
                external_id=code,
                external_url=hydrant_values["external_url"],
                last_synced_at=now,
                raw_metadata=normalize_snapshot_value(item),
            )
            course_stats["created"] += 1
        else:
            if not protected:
                # Hydrant may update only courses that it already owns. An
                # independently curated course keeps its provenance and curated
                # metadata even when its code also appears in Hydrant.
                course.external_source = "hydrant"
                course.external_id = code
                course.external_url = hydrant_values["external_url"]
                course.last_synced_at = now
                course.raw_metadata = normalize_snapshot_value(item)
                course.department = department
                course.title = hydrant_values["title"]
                course.description = hydrant_values["description"]
                course.units = hydrant_values["units"]
                course.units_status = hydrant_values["units_status"]
                course.prerequisite_text = hydrant_values["prerequisite_text"]
                course.prerequisites_verified = prereq_verified and all(
                    Course.objects.filter(code=pc).exists() for pc in prereq_codes
                )

            if hydrant_managed:
                course.source_reference = "Hydrant (SIPB) MIT course data; upstream FireRoad/MIT catalog; retrieved from https://hydrant.mit.edu/latest.json"
                course.licence = "Upstream MIT/Hydrant terms apply; Independent MIT stores normalized references and availability, not official MIT credit."
                course.content_origin = "mit_public"

            after_values = {field: getattr(course, field) for field in tracked_fields}
            changed = before_values != after_values

            if changed and before_snapshot is not None:
                CourseVersion.objects.create(
                    course=course,
                    snapshot=before_snapshot,
                    change_note="Hydrant synchronization update",
                    changed_by=None,
                )

            course.save()
            if changed:
                course_stats["updated"] += 1
            else:
                course_stats["unchanged"] += 1

        # Create structured prerequisites where parsing is reliable. Hydrant must
        # not attach prerequisites to an independently curated course.
        if not protected and course.prerequisites_verified:
            for pc in prereq_codes:
                prereq_course = Course.objects.filter(code=pc).first()
                if prereq_course is not None and prereq_course.pk != course.pk:
                    Prerequisite.objects.get_or_create(
                        course=course,
                        prerequisite=prereq_course,
                        kind=Prerequisite.Kind.PREREQUISITE,
                        defaults={"note": "Hydrant synchronization"},
                    )

        # Term-level offering.
        offering = CourseOffering.objects.filter(course=course, term=term).filter(section__in=("", "1")).first()
        offering_values = {
            "instructor_name": str(item.get("inCharge") or "").strip(),
            "modality": "online" if item.get("virtualStatus") else "in_person",
            "notes": "Schedule to be announced" if item.get("tba") else "",
        }
        offering_stats["fetched"] += 1
        offering_stats["validated"] += 1
        try:
            if offering is None:
                offering = CourseOffering.objects.create(
                    course=course,
                    term=term,
                    section="",
                    external_source="hydrant",
                    external_id=code,
                    last_synced_at=now,
                    **offering_values,
                )
                offering_stats["created"] += 1
            else:
                offering_before = {
                    "instructor_name": offering.instructor_name,
                    "modality": offering.modality,
                    "notes": offering.notes,
                    "external_source": offering.external_source,
                    "external_id": offering.external_id,
                }
                offering.section = ""
                offering.external_source = "hydrant"
                offering.external_id = code
                offering.last_synced_at = now
                for field, value in offering_values.items():
                    setattr(offering, field, value)
                offering.save()
                if _changed(offering, offering_before):
                    offering_stats["updated"] += 1
                else:
                    offering_stats["unchanged"] += 1
        except Exception as exc:
            offering_stats["failed"] += 1
            if diagnostics is not None:
                diagnostics.append({"stage": "offering", "subject": code, "category": "Failed", "message": str(exc)})
            raise CourseImportError("offering", f"{code}: {exc}", delta) from exc

        section_kinds = item.get("sectionKinds")
        if not isinstance(section_kinds, list):
            section_kinds = []
            for kind in ("lecture", "recitation", "lab", "design"):
                if isinstance(item.get(f"{kind}Sections"), list) and item.get(f"{kind}Sections"):
                    section_kinds.append(kind)

        for kind in section_kinds:
            if kind not in SECTION_KIND_MAP:
                # Unknown section kind: treat the kind as one skipped unit for
                # both sections and meetings so fetched and skipped stay aligned.
                section_stats["fetched"] += 1
                section_stats["skipped"] += 1
                meeting_stats["fetched"] += 1
                meeting_stats["skipped"] += 1
                if diagnostics is not None:
                    diagnostics.append({"stage": "section", "subject": code, "category": "Skipped", "message": f"Unknown section kind {kind!r}."})
                    diagnostics.append({"stage": "meeting", "subject": code, "category": "Skipped", "message": f"Unknown section kind {kind!r}."})
                continue
            section_kind = SECTION_KIND_MAP[kind]
            meeting_kind = MEETING_KIND_MAP[kind]
            sections = item.get(f"{kind}Sections")
            raw_sections = item.get(f"{kind}RawSections")
            if not isinstance(sections, list):
                # Malformed section collection: one skipped unit per category.
                section_stats["fetched"] += 1
                section_stats["skipped"] += 1
                meeting_stats["fetched"] += 1
                meeting_stats["skipped"] += 1
                if diagnostics is not None:
                    diagnostics.append({"stage": "section", "subject": code, "category": "Skipped", "message": f"Malformed {kind} section collection."})
                    diagnostics.append({"stage": "meeting", "subject": code, "category": "Skipped", "message": f"Malformed {kind} section collection."})
                continue
            if not isinstance(raw_sections, list):
                raw_sections = []
            for index, section_data in enumerate(sections):
                section_stats["fetched"] += 1
                if not isinstance(section_data, list) or len(section_data) < 2:
                    section_stats["skipped"] += 1
                    if diagnostics is not None:
                        diagnostics.append({"stage": "section", "subject": code, "category": "Skipped", "message": f"Malformed {kind} section entry."})
                    continue
                slots = section_data[0]
                location = str(section_data[1] or "").strip()
                if not isinstance(slots, list):
                    section_stats["skipped"] += 1
                    if diagnostics is not None:
                        diagnostics.append({"stage": "section", "subject": code, "category": "Skipped", "message": f"Malformed {kind} section slots."})
                    continue
                section_stats["validated"] += 1
                raw_key = raw_sections[index] if index < len(raw_sections) and isinstance(raw_sections[index], str) else f"{kind}:{index}"
                label = raw_key if len(raw_key) <= 80 else f"{kind.title()} {index + 1}"
                try:
                    with transaction.atomic():
                        section_obj = CourseSection.objects.filter(
                            offering=offering, kind=section_kind, external_key=raw_key
                        ).first()
                        section_values = {
                            "label": label,
                            "location": location,
                            "raw_schedule": raw_key,
                            "last_synced_at": now,
                            "is_active": True,
                        }
                        if section_obj is None:
                            section_obj = CourseSection.objects.create(
                                offering=offering,
                                kind=section_kind,
                                external_key=raw_key,
                                **section_values,
                            )
                            section_stats["created"] += 1
                        else:
                            before = {
                                "label": section_obj.label,
                                "location": section_obj.location,
                                "raw_schedule": section_obj.raw_schedule,
                            }
                            for field, value in section_values.items():
                                setattr(section_obj, field, value)
                            if _changed(section_obj, before):
                                section_obj.save()
                                section_stats["updated"] += 1
                            else:
                                section_obj.save(update_fields=["last_synced_at", "is_active"])
                                section_stats["unchanged"] += 1

                        for slot in slots:
                            meeting_stats["fetched"] += 1
                            if not isinstance(slot, (list, tuple)) or len(slot) != 2:
                                meeting_stats["skipped"] += 1
                                if diagnostics is not None:
                                    diagnostics.append({"stage": "meeting", "subject": code, "category": "Skipped", "message": f"Malformed {kind} meeting slot."})
                                continue
                            try:
                                start_index = int(slot[0])
                                duration = int(slot[1])
                                day_of_week, start_time = slot_to_time(start_index)
                            except (TypeError, ValueError):
                                meeting_stats["skipped"] += 1
                                if diagnostics is not None:
                                    diagnostics.append({"stage": "meeting", "subject": code, "category": "Skipped", "message": f"Invalid {kind} meeting slot index."})
                                continue
                            end_minutes = start_time.hour * 60 + start_time.minute + duration * 30
                            if end_minutes >= 1440:
                                meeting_stats["skipped"] += 1
                                if diagnostics is not None:
                                    diagnostics.append({"stage": "meeting", "subject": code, "category": "Skipped", "message": f"Meeting end time {end_minutes} minutes exceeds 1440 (midnight); unsupported next-day end time."})
                                continue
                            try:
                                end_time = time(hour=end_minutes // 60, minute=end_minutes % 60)
                            except ValueError:
                                meeting_stats["skipped"] += 1
                                if diagnostics is not None:
                                    diagnostics.append({"stage": "meeting", "subject": code, "category": "Skipped", "message": f"Invalid meeting end time: {end_minutes} minutes."})
                                continue
                            meeting_stats["validated"] += 1
                            try:
                                meeting = ClassMeeting.objects.filter(
                                    section=section_obj,
                                    offering=offering,
                                    kind=meeting_kind,
                                    day_of_week=day_of_week,
                                    start_time=start_time,
                                ).first()
                                meeting_values = {
                                    "end_time": end_time,
                                    "location": location,
                                    "notes": label,
                                    "is_active": True,
                                    "last_synced_at": now,
                                }
                                if meeting is None:
                                    meeting = ClassMeeting.objects.create(
                                        offering=offering,
                                        section=section_obj,
                                        kind=meeting_kind,
                                        day_of_week=day_of_week,
                                        start_time=start_time,
                                        end_time=end_time,
                                        location=location,
                                        notes=label,
                                        is_active=True,
                                        last_synced_at=now,
                                    )
                                    meeting_stats["created"] += 1
                                else:
                                    before = {
                                        "end_time": meeting.end_time,
                                        "location": meeting.location,
                                        "notes": meeting.notes,
                                    }
                                    for field, value in meeting_values.items():
                                        setattr(meeting, field, value)
                                    if _changed(meeting, before):
                                        meeting.save()
                                        meeting_stats["updated"] += 1
                                    else:
                                        meeting.save(update_fields=["last_synced_at", "is_active"])
                                        meeting_stats["unchanged"] += 1
                                observed["meetings"].add(meeting.id)
                            except Exception as exc:
                                meeting_stats["failed"] += 1
                                if diagnostics is not None:
                                    diagnostics.append({"stage": "meeting", "subject": code, "category": "Failed", "message": str(exc)})
                                raise CourseImportError("meeting", f"{code}: {exc}", delta) from exc
                        observed["sections"].add(section_obj.id)
                except CourseImportError:
                    raise
                except Exception as exc:
                    section_stats["failed"] += 1
                    if diagnostics is not None:
                        diagnostics.append({"stage": "section", "subject": code, "category": "Failed", "message": str(exc)})
                    raise CourseImportError("section", f"{code}: {exc}", delta) from exc

    except CourseImportError:
        raise
    except Exception as exc:
        course_stats["failed"] += 1
        if diagnostics is not None:
            diagnostics.append({"stage": "course", "subject": code, "category": "Failed", "message": str(exc)})
        raise CourseImportError("course", f"{code}: {exc}", delta) from exc

    # Reset DB-change counters if an exception occurred is handled by caller via attached delta.
    if counters is not None:
        _merge_counts(counters, delta)
    return delta


def _changed(instance, values):
    return any(getattr(instance, field) != value for field, value in values.items())


class Command(BaseCommand):
    help = "Synchronize MIT subject and offering data from the public Hydrant dataset."

    def add_arguments(self, parser):
        parser.add_argument("--source-url", default=SOURCE_URL)
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument("--limit", type=int, default=0)

    def _print_diagnostics(self, stream, diagnostics):
        if not diagnostics:
            return
        # Group repeated diagnostics to keep output compact.
        groups = {}
        for entry in diagnostics:
            key = (entry.get("stage", "?"), entry.get("category", "?"), entry.get("message", ""))
            groups.setdefault(key, {"count": 0, "subjects": []})
            groups[key]["count"] += 1
            subject = entry.get("subject")
            if subject and subject not in groups[key]["subjects"] and len(groups[key]["subjects"]) < 5:
                groups[key]["subjects"].append(subject)
        stream.write("Diagnostic summary (skipped/failed records):")
        for (stage, category, message), info in list(groups.items())[:25]:
            subjects = ", ".join(info["subjects"])
            suffix = f" (subjects: {subjects})" if subjects else ""
            stream.write(f"  [{stage}] {category}: {message} x{info['count']}{suffix}")
        if len(groups) > 25:
            stream.write(f"  ... and {len(groups) - 25} more diagnostic groups")

    def handle(self, *args, **options):
        source_url = options["source_url"]
        dry_run = bool(options["dry_run"])
        limit = int(options["limit"] or 0)
        if limit < 0:
            raise CommandError("--limit must be zero or positive.")
        self.stdout.write(f"Fetching {source_url} ...")
        lock = None
        lock_token = uuid.uuid4().hex
        run = None
        now = django_timezone.now()
        counts = _new_counts()
        errors = []
        diagnostics = []
        term_code = ""
        set_current = not dry_run and limit == 0
        observed = {"sections": set(), "meetings": set()}
        try:
            with transaction.atomic():
                lock = CatalogSyncLock.objects.select_for_update().filter(name=LOCK_NAME).first()
                if lock is None:
                    lock = CatalogSyncLock.objects.create(name=LOCK_NAME, locked_at=now, locked_token=lock_token)
                else:
                    if lock.locked_at is not None:
                        age = now - lock.locked_at
                        if age.total_seconds() < LOCK_TIMEOUT_MINUTES * 60:
                            raise CommandError("Another catalogue synchronization is already running.")
                    lock.locked_at = now
                    lock.locked_token = lock_token
                    lock.save()

                if not dry_run:
                    run = CatalogSyncRun.objects.create(source_url=source_url, status=CatalogSyncRun.Status.RUNNING)

                payload = fetch_json(source_url)
                validate_payload(payload)
                term_code, kind, start_date, end_date = parse_term_info(payload["termInfo"])
                if run is not None:
                    run.term_code = term_code
                    run.save(update_fields=["term_code"])

                term, _ = AcademicTerm.objects.update_or_create(
                    code=term_code,
                    defaults={
                        "name": f"{kind.title()} {term_code[:4]}",
                        "kind": kind,
                        "start_date": start_date,
                        "end_date": end_date,
                    },
                )

                items = list(payload["classes"].values())
                if limit:
                    items = items[:limit]

                for item in items:
                    try:
                        with transaction.atomic():
                            delta = import_class(item, term, now, observed=observed, diagnostics=diagnostics)
                        for _cat in delta:
                            _validate_category_accounting(delta[_cat], _cat)
                        _merge_counts(counts, delta)
                    except CourseImportError as exc:
                        delta = exc.counts_delta
                        if delta is not None:
                            # The per-item transaction rolled back, so provisional
                            # created/updated/unchanged records did not persist.
                            # Convert them to rolled_back (not failed, and not
                            # silently dropped) so the invariant holds.
                            for category in delta:
                                for key in ("created", "updated", "unchanged"):
                                    rolled = delta[category][key]
                                    delta[category]["rolled_back"] += rolled
                                    delta[category][key] = 0
                                _validate_category_accounting(delta[category], category)
                            _merge_counts(counts, delta)

                        errors.append(
                            {
                                "external_id": _safe_external_id(item),
                                "course": _safe_external_id(item),
                                "stage": exc.stage,
                                "category": type(exc.__cause__ or exc).__name__,
                                "message": str(exc),
                            }
                        )
                    except Exception as exc:
                        errors.append(
                            {
                                "external_id": _safe_external_id(item),
                                "course": _safe_external_id(item),
                                "stage": "unexpected",
                                "category": type(exc).__name__,
                                "message": str(exc),
                            }
                        )
                        counts["courses"]["failed"] += 1

                for _cat in counts:
                    _validate_category_accounting(counts[_cat], _cat)

                if set_current and not errors:
                    AcademicTerm.objects.filter(code=term_code).update(is_current=True)
                    AcademicTerm.objects.exclude(code=term_code).update(is_current=False)

                # Reconcile stale source-managed records only for complete runs.
                if set_current and not errors and limit == 0 and not dry_run:
                    stale_sections = CourseSection.objects.filter(offering__term=term).filter(
                        Q(last_synced_at__isnull=False) | ~Q(external_key="")
                    ).exclude(id__in=observed["sections"])
                    stale_sections.update(is_active=False)
                    stale_meetings = ClassMeeting.objects.filter(offering__term=term, last_synced_at__isnull=False).exclude(
                        id__in=observed["meetings"]
                    )
                    stale_meetings.update(is_active=False)

                if dry_run:
                    raise RuntimeError("dry-run rollback")
        except RuntimeError as exc:
            if str(exc) != "dry-run rollback":
                if run is not None:
                    run.status = CatalogSyncRun.Status.FAILED
                    run.finished_at = django_timezone.now()
                    run.counts = counts
                    run.errors = errors + [str(exc)]
                    run.save()
                raise CommandError(str(exc)) from exc
            self._print_diagnostics(self.stdout, diagnostics)
            self.stdout.write(self.style.WARNING(f"Dry run complete; no changes were saved: {counts}"))
            return
        except Exception as exc:
            if run is not None:
                run.status = CatalogSyncRun.Status.FAILED
                run.finished_at = django_timezone.now()
                run.counts = counts
                run.errors = errors + [str(exc)]
                run.save()
            raise CommandError(f"Hydrant synchronization failed: {exc}") from exc
        finally:
            if lock is not None:
                try:
                    with transaction.atomic():
                        current = CatalogSyncLock.objects.select_for_update().filter(pk=lock.pk).first()
                        if current is not None and current.locked_token == lock_token:
                            current.locked_at = None
                            current.locked_token = ""
                            current.save()
                except Exception:
                    pass

        if run is not None:
            processing_failed = False
            has_skips = False
            for _cat in counts:
                if counts[_cat].get("failed", 0) > 0 or counts[_cat].get("rolled_back", 0) > 0:
                    processing_failed = True
                if counts[_cat].get("skipped", 0) > 0:
                    has_skips = True
            if any(isinstance(e, dict) and e.get("stage") not in ("validation",) for e in errors):
                processing_failed = True
            # Unexpected top-level exception already handled as FAILED above.
            if processing_failed:
                run.status = CatalogSyncRun.Status.PARTIAL
            elif has_skips:
                run.status = CatalogSyncRun.Status.SUCCESS_WITH_SKIPS
            else:
                run.status = CatalogSyncRun.Status.SUCCESS
            run.finished_at = django_timezone.now()
            run.counts = counts
            run.errors = errors
            run.save()

        self._print_diagnostics(self.stdout, diagnostics)

        # Summarize completeness.
        completeness = "complete" if (limit == 0 and not errors) else ("limited" if limit else "partial")
        if errors:
            self.stdout.write(self.style.WARNING(f"Hydrant sync completed with {len(errors)} failed records ({completeness}): {counts}"))
        else:
            self.stdout.write(self.style.SUCCESS(f"Hydrant sync complete ({completeness}): {counts}"))
