from rest_framework import serializers, viewsets
from rest_framework.decorators import action, api_view
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.catalog.models import CourseOffering
from .models import Timetable, TimetableEntry
from .solver import find_conflicts, generate_schedules


class TimetableEntrySerializer(serializers.ModelSerializer):
    course_code = serializers.CharField(source="course.code", read_only=True)
    course_title = serializers.CharField(source="course.title", read_only=True)
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)

    class Meta:
        model = TimetableEntry
        fields = [
            "id", "timetable", "offering", "meeting", "course", "course_code", "course_title",
            "kind", "kind_label", "title", "day_of_week", "start_time", "end_time",
            "location", "online_url", "notes", "is_custom",
        ]
        extra_kwargs = {
            "kind": {"required": False}, "title": {"required": False}, "day_of_week": {"required": False},
            "start_time": {"required": False}, "end_time": {"required": False},
        }

    def validate(self, attrs):
        meeting = attrs.get("meeting")
        if meeting is None and getattr(self.instance, "meeting", None) is None:
            missing = [f for f in ("kind", "title", "day_of_week", "start_time", "end_time") if attrs.get(f) in (None, "") and getattr(self.instance, f, None) in (None, "")]
            if missing:
                raise serializers.ValidationError({f: "This field is required." for f in missing})
        start = attrs.get("start_time") or getattr(self.instance, "start_time", None)
        end = attrs.get("end_time") or getattr(self.instance, "end_time", None)
        if start and end and end <= start:
            raise serializers.ValidationError({"end_time": "End time must be after start time."})
        day = attrs.get("day_of_week", getattr(self.instance, "day_of_week", None))
        if day is not None and not 0 <= day <= 6:
            raise serializers.ValidationError({"day_of_week": "Use 0 (Monday) to 6 (Sunday)."})
        return attrs


class TimetableSerializer(serializers.ModelSerializer):
    entries = TimetableEntrySerializer(many=True, read_only=True)
    term_code = serializers.CharField(source="term.code", read_only=True)

    class Meta:
        model = Timetable
        fields = ["id", "student", "term", "term_code", "name", "notes", "entries", "created_at", "updated_at"]
        read_only_fields = ["student"]


class TimetableViewSet(viewsets.ModelViewSet):
    serializer_class = TimetableSerializer

    def get_queryset(self):
        qs = Timetable.objects.filter(student=self.request.user).prefetch_related("entries__course")
        if self.request.query_params.get("term"):
            qs = qs.filter(term_id=self.request.query_params["term"])
        return qs

    def perform_create(self, serializer):
        serializer.save(student=self.request.user)

    @action(detail=True, methods=["get"])
    def conflicts(self, request, pk=None):
        entries = list(self.get_object().entries.all())
        return Response({"conflicts": find_conflicts(entries)})


class TimetableEntryViewSet(viewsets.ModelViewSet):
    serializer_class = TimetableEntrySerializer

    def get_queryset(self):
        qs = TimetableEntry.objects.filter(timetable__student=self.request.user).select_related("course")
        if self.request.query_params.get("timetable"):
            qs = qs.filter(timetable_id=self.request.query_params["timetable"])
        return qs

    def _check_owner(self, timetable):
        if timetable.student_id != self.request.user.pk:
            raise PermissionDenied("You can only edit your own timetable.")

    def perform_create(self, serializer):
        timetable = serializer.validated_data["timetable"]
        self._check_owner(timetable)
        meeting = serializer.validated_data.get("meeting")
        if meeting is not None:
            serializer.save(
                offering=meeting.offering, course=meeting.offering.course, day_of_week=meeting.day_of_week,
                start_time=meeting.start_time, end_time=meeting.end_time, location=meeting.location,
                online_url=meeting.online_url, kind=meeting.kind,
                title=serializer.validated_data.get("title") or f"{meeting.offering.course.code} {meeting.get_kind_display()}",
            )
        elif serializer.validated_data.get("offering") is not None and not serializer.validated_data.get("course"):
            serializer.save(course=serializer.validated_data["offering"].course)
        else:
            serializer.save(is_custom=True)

    def perform_destroy(self, instance):
        self._check_owner(instance.timetable)
        instance.delete()


@api_view(["POST"])
def generate_schedules_view(request):
    """POST {term, course_codes|offerings, include_recitations, include_labs, limit, existing_entries}."""
    term_id = request.data.get("term")
    offering_ids = list(request.data.get("offerings") or [])
    course_codes = request.data.get("course_codes") or []
    if course_codes:
        offering_ids += list(
            CourseOffering.objects.filter(term_id=term_id, course__code__in=course_codes).values_list("id", flat=True)
        )
    offering_ids = list(dict.fromkeys(offering_ids))
    offerings = list(
        CourseOffering.objects.filter(id__in=offering_ids, term_id=term_id)
        .select_related("course")
        .prefetch_related("meetings")
    )
    include_recitations = request.data.get("include_recitations", True)
    include_labs = request.data.get("include_labs", True)
    filtered = []
    for o in offerings:
        kinds = {m.kind for m in o.meetings.all()}
        if ("lecture" in kinds) or (include_recitations and "recitation" in kinds) or (include_labs and "lab" in kinds):
            filtered.append(o)
    result = generate_schedules(
        filtered,
        limit=int(request.data.get("limit", 10)),
        existing_entries=request.data.get("existing_entries") or [],
    )
    return Response(result)
