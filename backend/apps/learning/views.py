import os

from django.http import Http404
from rest_framework import serializers, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.catalog.models import Course, CourseOffering
from apps.identity.media import STAFF_ROLES, safe_download_response
from apps.identity.models import notify, record_audit
from apps.identity.permissions import IsAcademicStaff, IsAdministrator
from .models import (
    ActivityCompletion, CourseAnnouncement, CourseModule, Enrolment, LearningActivity,
    Lecture, Reading, Resource,
)


class EnrolmentSerializer(serializers.ModelSerializer):
    course_code = serializers.CharField(source="offering.course.code", read_only=True)
    course_title = serializers.CharField(source="offering.course.title", read_only=True)
    units = serializers.DecimalField(source="offering.course.units", max_digits=4, decimal_places=2, read_only=True)
    term_code = serializers.CharField(source="offering.term.code", read_only=True)
    offering_id = serializers.IntegerField(source="offering.id", read_only=True)
    section = serializers.CharField(source="offering.section", read_only=True)
    modality = serializers.CharField(source="offering.modality", read_only=True)

    class Meta:
        model = Enrolment
        fields = ["id", "student", "offering", "offering_id", "course_code", "course_title", "units", "term_code", "section", "modality", "status", "created_at"]
        read_only_fields = ["student"]


class CourseModuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = CourseModule
        fields = ["id", "course", "week_number", "title", "description", "objectives"]


class LectureSerializer(serializers.ModelSerializer):
    class Meta:
        model = Lecture
        fields = ["id", "course", "module", "title", "summary", "video_url", "notes_url", "transcript", "source_label", "order"]


class ReadingSerializer(serializers.ModelSerializer):
    class Meta:
        model = Reading
        fields = ["id", "course", "module", "title", "resource_type", "reference", "url", "required", "order"]


class LearningActivitySerializer(serializers.ModelSerializer):
    completed = serializers.SerializerMethodField()

    class Meta:
        model = LearningActivity
        fields = ["id", "course", "module", "title", "kind", "description", "estimated_minutes", "order", "completed"]

    def get_completed(self, obj):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return False
        completed_ids = self.context.get("completed_ids")
        if completed_ids is None:
            completed_ids = set(ActivityCompletion.objects.filter(user=request.user, activity__course_id=obj.course_id).values_list("activity_id", flat=True))
            self.context["completed_ids"] = completed_ids
        return obj.id in completed_ids


class ResourceSerializer(serializers.ModelSerializer):
    file_url = serializers.SerializerMethodField()

    class Meta:
        model = Resource
        fields = ["id", "course", "module", "title", "kind", "file", "file_url", "url", "uploaded_by", "created_at"]
        read_only_fields = ["uploaded_by"]

    def get_file_url(self, obj):
        if not obj.file:
            return None
        # Authenticated download endpoint; never expose the raw /media/ path.
        path = f"/api/media/resources/{obj.pk}/"
        request = self.context.get("request")
        return request.build_absolute_uri(path) if request else path

    def validate(self, attrs):
        if not attrs.get("file") and not attrs.get("url") and not getattr(self.instance, "file", None) and not getattr(self.instance, "url", ""):
            raise serializers.ValidationError("Provide a file or a URL.")
        upload = attrs.get("file")
        if upload is not None:
            from django.conf import settings
            ext = ("." + upload.name.rsplit(".", 1)[-1].lower()) if "." in upload.name else ""
            if ext not in settings.ALLOWED_UPLOAD_EXTENSIONS:
                raise serializers.ValidationError({"file": f"File type '{ext or '(none)'}' is not allowed. Allowed: {', '.join(settings.ALLOWED_UPLOAD_EXTENSIONS)}"})
            if upload.size > settings.MAX_UPLOAD_SIZE:
                raise serializers.ValidationError({"file": f"File is larger than the {settings.MAX_UPLOAD_SIZE // (1024 * 1024)} MB limit."})
        return attrs


class CourseAnnouncementSerializer(serializers.ModelSerializer):
    class Meta:
        model = CourseAnnouncement
        fields = ["id", "course", "title", "body", "author_name", "created_at"]


def _check_staff(user):
    if not user.has_role("administrator", "professor", "teaching_assistant", "laboratory_instructor"):
        raise PermissionDenied("Only academic staff or administrators can change course content.")


class StaffWriteMixin:
    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS") or self.action in ("complete", "uncomplete"):
            return super().get_permissions()
        return [IsAcademicStaff()]

    def perform_create(self, serializer):
        _check_staff(self.request.user)
        serializer.save()

    def perform_update(self, serializer):
        _check_staff(self.request.user)
        serializer.save()


class EnrolmentViewSet(viewsets.ModelViewSet):
    serializer_class = EnrolmentSerializer

    def get_queryset(self):
        return Enrolment.objects.filter(student=self.request.user).select_related("offering__course", "offering__term")

    def perform_create(self, serializer):
        offering = serializer.validated_data["offering"]
        if Enrolment.objects.filter(student=self.request.user, offering=offering).exists():
            raise ValidationError("You are already enrolled in this offering.")
        existing = Enrolment.objects.filter(student=self.request.user, offering__course=offering.course, offering__term=offering.term).first()
        if existing:
            raise ValidationError("You already have this course in this term.")
        enr = serializer.save(student=self.request.user)
        record_audit(self.request.user, "enrolment.create", "Enrolment", enr.pk, {"course": offering.course.code, "term": offering.term.code})
        from apps.calendar.views import _dates_for_day  # noqa: F401  (calendar derives events from this enrolment)

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        """Complete a course: creates/updates the academic record from the final grade if present."""
        enr = self.get_object()
        from apps.records.services import complete_enrolment
        record = complete_enrolment(enr, actor=request.user)
        return Response({"enrolment": self.get_serializer(enr).data, "record": record})


class CourseModuleViewSet(StaffWriteMixin, viewsets.ModelViewSet):
    serializer_class = CourseModuleSerializer
    queryset = CourseModule.objects.all()

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.query_params.get("course"):
            qs = qs.filter(course_id=self.request.query_params["course"])
        return qs


class LectureViewSet(StaffWriteMixin, viewsets.ModelViewSet):
    serializer_class = LectureSerializer
    queryset = Lecture.objects.all()

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.query_params.get("course"):
            qs = qs.filter(course_id=self.request.query_params["course"])
        return qs


class ReadingViewSet(StaffWriteMixin, viewsets.ModelViewSet):
    serializer_class = ReadingSerializer
    queryset = Reading.objects.all()

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.query_params.get("course"):
            qs = qs.filter(course_id=self.request.query_params["course"])
        return qs


class LearningActivityViewSet(StaffWriteMixin, viewsets.ModelViewSet):
    serializer_class = LearningActivitySerializer
    queryset = LearningActivity.objects.all()

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.query_params.get("course"):
            qs = qs.filter(course_id=self.request.query_params["course"])
        return qs

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        activity = self.get_object()
        _, created = ActivityCompletion.objects.get_or_create(user=request.user, activity=activity)
        return Response({"activity": activity.id, "completed": True, "new": created})

    @action(detail=True, methods=["post"])
    def uncomplete(self, request, pk=None):
        activity = self.get_object()
        ActivityCompletion.objects.filter(user=request.user, activity=activity).delete()
        return Response({"activity": activity.id, "completed": False})


class ResourceViewSet(StaffWriteMixin, viewsets.ModelViewSet):
    serializer_class = ResourceSerializer
    queryset = Resource.objects.all()

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.query_params.get("course"):
            qs = qs.filter(course_id=self.request.query_params["course"])
        return qs

    def perform_create(self, serializer):
        _check_staff(self.request.user)
        resource = serializer.save(uploaded_by=self.request.user)
        record_audit(self.request.user, "resource.upload", "Resource", resource.pk, {"course": resource.course_id, "title": resource.title})
        # Notify enrolled students (excluding uploader).
        for enr in Enrolment.objects.filter(offering__course=resource.course).exclude(student=self.request.user).select_related("student"):
            notify(enr.student, f"New resource in {resource.course.code}", resource.title, "learning", f"/courses/{resource.course_id}")


class AnnouncementViewSet(StaffWriteMixin, viewsets.ModelViewSet):
    serializer_class = CourseAnnouncementSerializer
    queryset = CourseAnnouncement.objects.all()

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.query_params.get("course"):
            qs = qs.filter(course_id=self.request.query_params["course"])
        return qs


@api_view(["GET"])
def course_workspace(request, course_id):
    """Aggregated workspace for one course: everything the LMS needs in one request."""
    from apps.assessment.models import Assessment, Submission
    from apps.identity.serializers import UserSerializer

    try:
        course = Course.objects.select_related("department").prefetch_related("prerequisite_links__prerequisite", "offerings__term", "offerings__meetings").get(pk=course_id)
    except Course.DoesNotExist:
        return Response({"detail": "Course not found."}, status=404)
    user = request.user
    enrolled = Enrolment.objects.filter(student=user, offering__course=course).exclude(status="dropped").select_related("offering__term")
    ctx = {"request": request}
    modules = CourseModule.objects.filter(course=course).prefetch_related("lectures", "readings", "activities", "resources")
    completed = set(ActivityCompletion.objects.filter(user=user, activity__course=course).values_list("activity_id", flat=True))
    ctx["completed_ids"] = completed
    assessments = Assessment.objects.filter(course=course, published=True).order_by("due_at")
    submitted_ids = set(Submission.objects.filter(student=user, assessment__course=course).values_list("assessment_id", flat=True))
    activities_total = LearningActivity.objects.filter(course=course).count()
    return Response({
        "course": {
            "id": course.id, "code": course.code, "title": course.title, "department": course.department.name,
            "description": course.description, "units": float(course.units), "syllabus": course.syllabus,
            "learning_objectives": course.learning_objectives, "lecture_information": course.lecture_information,
            "required_readings": course.required_readings, "assessment_structure": course.assessment_structure,
            "lab_requirements": course.lab_requirements, "source_reference": course.source_reference,
            "is_verified": course.is_verified, "content_origin": course.content_origin, "licence": course.licence,
            "prerequisites": [{"code": l.prerequisite.code, "title": l.prerequisite.title, "kind": l.kind} for l in course.prerequisite_links.all()],
        },
        "offerings": [{"id": o.id, "term": o.term.code, "term_id": o.term_id, "section": o.section, "modality": o.modality, "instructor_name": o.instructor_name, "meetings": [{"kind": m.kind, "day_of_week": m.day_of_week, "start_time": str(m.start_time), "end_time": str(m.end_time), "location": m.location, "online_url": m.online_url} for m in o.meetings.all()]} for o in course.offerings.all()],
        "enrolments": EnrolmentSerializer(enrolled, many=True).data,
        "modules": [{
            "id": m.id, "week_number": m.week_number, "title": m.title, "description": m.description, "objectives": m.objectives,
            "lectures": LectureSerializer(m.lectures.all(), many=True, context=ctx).data,
            "readings": ReadingSerializer(m.readings.all(), many=True, context=ctx).data,
            "activities": LearningActivitySerializer(m.activities.all(), many=True, context=ctx).data,
            "resources": ResourceSerializer(m.resources.all(), many=True, context=ctx).data,
        } for m in modules],
        "unassigned_lectures": LectureSerializer(course.lectures.filter(module__isnull=True), many=True, context=ctx).data,
        "unassigned_readings": ReadingSerializer(course.readings.filter(module__isnull=True), many=True, context=ctx).data,
        "unassigned_activities": LearningActivitySerializer(course.activities.filter(module__isnull=True), many=True, context=ctx).data,
        "resources": ResourceSerializer(course.resources.all(), many=True, context=ctx).data,
        "announcements": CourseAnnouncementSerializer(course.announcements.all(), many=True, context=ctx).data,
        "assessments": [{
            "id": a.id, "title": a.title, "kind": a.kind, "due_at": a.due_at, "max_points": float(a.max_points),
            "submitted": a.id in submitted_ids, "is_exam": a.kind in ("midterm", "final", "quiz", "practical"),
        } for a in assessments],
        "progress": {"activities_completed": len(completed & set(LearningActivity.objects.filter(course=course).values_list("id", flat=True))), "activities_total": activities_total},
        "can_manage": user.has_role("administrator", "professor", "teaching_assistant", "laboratory_instructor"),
    })


def _can_access_resource(user, resource):
    """Staff/admin always; the uploader; or a student enrolled in the course."""
    if user.is_superuser or user.has_role(*STAFF_ROLES):
        return True
    if resource.uploaded_by_id == user.pk:
        return True
    return Enrolment.objects.filter(student=user, offering__course_id=resource.course_id).exclude(status="dropped").exists()


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def download_resource(request, pk):
    """Authorised download for a course resource file."""
    resource = Resource.objects.filter(pk=pk).first()
    if resource is None:
        raise Http404("File not found.")
    if not _can_access_resource(request.user, resource):
        raise PermissionDenied("You do not have access to this file.")
    return safe_download_response(resource.file, os.path.basename(resource.file.name) if resource.file else "")


@api_view(["GET"])
def my_courses(request):
    """Everything the student is enrolled in, with per-course progress."""
    enrolments = Enrolment.objects.filter(student=request.user).select_related("offering__course", "offering__term").prefetch_related("offering__meetings")
    data = []
    for e in enrolments:
        c = e.offering.course
        total = LearningActivity.objects.filter(course=c).count()
        done = ActivityCompletion.objects.filter(user=request.user, activity__course=c).count()
        data.append({
            "enrolment_id": e.id, "status": e.status, "term": e.offering.term.code, "term_id": e.offering.term_id,
            "offering_id": e.offering_id, "section": e.offering.section, "instructor_name": e.offering.instructor_name,
            "course_id": c.id, "code": c.code, "title": c.title, "units": float(c.units), "description": c.description,
            "progress": {"completed": done, "total": total, "percent": round(100 * done / total, 1) if total else 0.0},
        })
    return Response({"courses": data})
