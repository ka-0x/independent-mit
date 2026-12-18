"""Academic calendar: aggregates events from all apps, avoids duplicates, supports ICS."""
from datetime import date, datetime, timedelta

from django.conf import settings
from django.utils import timezone
from rest_framework import serializers, viewsets
from rest_framework.decorators import action, api_view
from rest_framework.response import Response

from apps.class_planner.models import TimetableEntry
from apps.learning.models import Enrolment
from .models import CalendarEvent


class CalendarEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = CalendarEvent
        fields = ["id", "title", "description", "kind", "starts_at", "ends_at", "all_day", "location", "course", "source", "source_id", "created_at"]
        read_only_fields = ["source", "source_id"]

    def validate(self, attrs):
        starts = attrs.get("starts_at") or getattr(self.instance, "starts_at", None)
        ends = attrs.get("ends_at") or getattr(self.instance, "ends_at", None)
        if starts and ends and ends < starts:
            raise serializers.ValidationError({"ends_at": "End must not be before start."})
        return attrs


class CalendarEventViewSet(viewsets.ModelViewSet):
    serializer_class = CalendarEventSerializer

    def get_queryset(self):
        qs = CalendarEvent.objects.filter(user=self.request.user)
        if self.request.query_params.get("start"):
            qs = qs.filter(ends_at__gte=self.request.query_params["start"])
        if self.request.query_params.get("end"):
            qs = qs.filter(starts_at__lte=self.request.query_params["end"])
        return qs

    def perform_create(self, serializer):
        serializer.save(user=self.request.user, source="manual")


def _dt(d, t=None):
    t = t or datetime.min.time()
    return timezone.make_aware(datetime.combine(d, t))


def collect_events(user, start=None, end=None):
    """Return a unified list of events from the calendar and every application that owns dates."""
    from apps.assessment.models import Assessment
    from apps.curriculum.models import AcademicTerm
    from apps.discussions.models import OfficeHourSlot

    events = []
    seen = set()

    def add(key, payload):
        if key in seen:
            return
        seen.add(key)
        events.append(payload)

    def in_range(s, e):
        if start and e < start:
            return False
        if end and s > end:
            return False
        return True

    # 1. Stored calendar events (personal, study, imported, holidays).
    for ev in CalendarEvent.objects.filter(user=user):
        if in_range(ev.starts_at, ev.ends_at):
            add(("calendar", ev.pk), {
                "id": f"cal-{ev.pk}", "source": ev.source, "kind": ev.kind, "title": ev.title,
                "description": ev.description, "starts_at": ev.starts_at.isoformat(), "ends_at": ev.ends_at.isoformat(),
                "all_day": ev.all_day, "location": ev.location, "course": ev.course_id, "editable_id": ev.pk,
            })

    # 2. Academic terms (semester start/end, IAP, summer).
    for term in AcademicTerm.objects.all():
        s, e = _dt(term.start_date, datetime.min.time()), _dt(term.end_date, datetime.max.time())
        if in_range(s, e):
            add(("term-start", term.pk), {"id": f"term-{term.pk}-start", "source": "academic_calendar", "kind": "milestone", "title": f"{term.name} begins", "description": f"{term.get_kind_display()} term {term.code}", "starts_at": s.isoformat(), "ends_at": _dt(term.start_date, datetime.max.time()).isoformat(), "all_day": True, "location": "", "course": None})
            add(("term-end", term.pk), {"id": f"term-{term.pk}-end", "source": "academic_calendar", "kind": "milestone", "title": f"{term.name} ends", "description": f"{term.get_kind_display()} term {term.code}", "starts_at": _dt(term.end_date).isoformat(), "ends_at": e.isoformat(), "all_day": True, "location": "", "course": None})

    # 3. Class meetings of registered/planned enrolments and timetable entries.
    enrolled_offerings = Enrolment.objects.filter(student=user).exclude(status="dropped").select_related("offering__course", "offering__term").prefetch_related("offering__meetings")
    for enr in enrolled_offerings:
        o = enr.offering
        for m in o.meetings.all():
            for d in _dates_for_day(o.term.start_date, o.term.end_date, m.day_of_week):
                s, e = _dt(d, m.start_time), _dt(d, m.end_time)
                if in_range(s, e):
                    add(("meeting", m.pk, d.isoformat()), {"id": f"meeting-{m.pk}-{d}", "source": "class_planner", "kind": m.kind, "title": f"{o.course.code} {m.get_kind_display()}", "description": f"{o.course.title} — section {o.section}", "starts_at": s.isoformat(), "ends_at": e.isoformat(), "all_day": False, "location": m.location, "online_url": m.online_url, "course": o.course_id})
        for tt in TimetableEntry.objects.filter(timetable__student=user, timetable__term=o.term, is_custom=True).select_related("course"):
            for d in _dates_for_day(o.term.start_date, o.term.end_date, tt.day_of_week):
                s, e = _dt(d, tt.start_time), _dt(d, tt.end_time)
                if in_range(s, e):
                    add(("timetable", tt.pk, d.isoformat()), {"id": f"tt-{tt.pk}-{d}", "source": "class_planner", "kind": tt.kind, "title": tt.title, "description": tt.notes, "starts_at": s.isoformat(), "ends_at": e.isoformat(), "all_day": False, "location": tt.location, "course": tt.course_id})

    # 4. Assessment deadlines for enrolled courses (created in the LMS/Assessment app).
    course_ids = list(enrolled_offerings.values_list("offering__course_id", flat=True))
    for a in Assessment.objects.filter(course_id__in=course_ids, published=True).exclude(due_at=None).select_related("course"):
        s, e = a.due_at - timedelta(minutes=30), a.due_at
        if in_range(s, e):
            add(("assessment-due", a.pk), {"id": f"assessment-{a.pk}-due", "source": "assessment", "kind": "exam" if a.kind in ("midterm", "final", "quiz", "practical") else "deadline", "title": f"{'Exam' if a.kind in ('midterm', 'final', 'practical') else 'Due'}: {a.course.code} — {a.title}", "description": a.instructions[:300], "starts_at": s.isoformat(), "ends_at": e.isoformat(), "all_day": False, "location": "", "course": a.course_id, "assessment_id": a.pk})

    # 5. Examination dates (explicit exam dates).
    for a in Assessment.objects.filter(course_id__in=course_ids, published=True, exam_date__isnull=False).select_related("course"):
        s, e = a.exam_date, a.exam_date + timedelta(hours=2)
        if in_range(s, e):
            add(("exam-date", a.pk), {"id": f"exam-{a.pk}", "source": "assessment", "kind": "exam", "title": f"Examination: {a.course.code} — {a.title}", "description": "", "starts_at": s.isoformat(), "ends_at": e.isoformat(), "all_day": False, "location": "", "course": a.course_id})

    # 6. Office hours.
    for slot in OfficeHourSlot.objects.filter(course_id__in=course_ids).select_related("course"):
        events.append({"id": f"office-{slot.pk}", "source": "discussions", "kind": "office_hours", "title": f"Office hours: {slot.course.code} ({slot.host_name})", "description": slot.mode, "rrule_day": slot.day_of_week, "starts_at": None, "ends_at": None, "start_time": str(slot.start_time), "end_time": str(slot.end_time), "all_day": False, "location": slot.location, "course": slot.course_id})

    events.sort(key=lambda x: x.get("starts_at") or "")
    return events


def _dates_for_day(start, end, day_of_week, limit_days=200):
    """Yield dates in [start, end] falling on day_of_week (0=Monday). Capped for performance."""
    d = start
    d += timedelta(days=(day_of_week - d.weekday()) % 7)
    count = 0
    while d <= end and count < limit_days:
        yield d
        d += timedelta(days=7)
        count += 1


@api_view(["GET"])
def unified_events(request):
    start = end = None
    if request.query_params.get("start"):
        start = timezone.make_aware(datetime.fromisoformat(request.query_params["start"].replace("Z", "+00:00")))
    if request.query_params.get("end"):
        end = timezone.make_aware(datetime.fromisoformat(request.query_params["end"].replace("Z", "+00:00")))
    return Response({"events": collect_events(request.user, start, end)})


def _ics_escape(text):
    return str(text or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _ics_dt(dt):
    from datetime import timezone as dt_timezone

    return dt.astimezone(dt_timezone.utc).strftime("%Y%m%dT%H%M%SZ")


@api_view(["GET"])
def export_ics(request):
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Independent MIT//Academic Calendar//EN", "CALSCALE:GREGORIAN"]
    for ev in collect_events(request.user):
        if not ev.get("starts_at"):
            continue
        lines += [
            "BEGIN:VEVENT",
            f"UID:{ev['id']}@independent-mit.local",
            f"DTSTAMP:{_ics_dt(timezone.now())}",
            f"DTSTART:{_ics_dt(datetime.fromisoformat(ev['starts_at']))}",
            f"DTEND:{_ics_dt(datetime.fromisoformat(ev['ends_at']))}",
            f"SUMMARY:{_ics_escape(ev['title'])}",
            f"DESCRIPTION:{_ics_escape(ev.get('description'))}",
            f"LOCATION:{_ics_escape(ev.get('location'))}",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    from django.http import HttpResponse

    resp = HttpResponse("\r\n".join(lines), content_type="text/calendar")
    resp["Content-Disposition"] = 'attachment; filename="independent-mit-calendar.ics"'
    return resp


def _parse_ics_dt(value):
    value = value.strip().split(":")[-1]
    for fmt in ("%Y%m%dT%H%M%SZ", "%Y%m%dT%H%M%S", "%Y%m%d"):
        try:
            dt = datetime.strptime(value, fmt)
            return timezone.make_aware(dt) if settings.USE_TZ else dt
        except ValueError:
            continue
    return None


@api_view(["POST"])
def import_ics(request):
    """Import an ICS file. Duplicate events are skipped by UID."""
    text = request.data.get("content", "")
    if not text:
        return Response({"detail": "No ICS content provided."}, status=400)
    events, created, skipped = [], 0, 0
    current = None
    for raw in text.splitlines():
        line = raw.strip()
        if line == "BEGIN:VEVENT":
            current = {}
        elif line == "END:VEVENT" and current is not None:
            events.append(current)
            current = None
        elif current is not None and ":" in line:
            key, value = line.split(":", 1)
            current[key.split(";")[0].upper()] = value
    for ev in events:
        starts = _parse_ics_dt(ev.get("DTSTART", ""))
        ends = _parse_ics_dt(ev.get("DTEND", "")) or (starts + timedelta(hours=1) if starts else None)
        if not starts or not ends:
            continue
        uid = ev.get("UID", "")[:80]
        title = (ev.get("SUMMARY") or "Imported event")[:200]
        if uid and CalendarEvent.objects.filter(user=request.user, source="ics_import", source_id=uid).exists():
            skipped += 1
            continue
        CalendarEvent.objects.create(
            user=request.user, title=title, description=(ev.get("DESCRIPTION") or "")[:2000], kind="personal",
            starts_at=starts, ends_at=ends, all_day="VALUE=DATE" in text.split("DTSTART")[0] if False else False,
            location=(ev.get("LOCATION") or "")[:150], source="ics_import", source_id=uid,
        )
        created += 1
    return Response({"imported": created, "skipped_duplicates": skipped, "total_events": len(events)})
