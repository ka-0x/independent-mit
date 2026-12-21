from django.db import transaction
from django.db.models import Q
from rest_framework import viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.curriculum.models import AcademicTerm
from apps.identity.models import record_audit
from apps.identity.permissions import IsAdministrator

from .models import ClassMeeting, Course, CourseOffering, CourseSection, CourseVersion, CurriculumCourse, Prerequisite
from .snapshot import course_snapshot
from .serializers import (
    ClassMeetingSerializer,
    CourseSectionSerializer,
    CourseListSerializer,
    CourseOfferingSerializer,
    CourseSerializer,
    CourseVersionSerializer,
    CurriculumCourseSerializer,
    PrerequisiteSerializer,
)

class CatalogReadAdminWriteMixin:
    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [IsAuthenticated()]
        return [IsAdministrator()]


class CourseViewSet(CatalogReadAdminWriteMixin, viewsets.ModelViewSet):
    queryset = Course.objects.select_related("department").prefetch_related(
        "prerequisite_links__prerequisite", "offerings__meetings", "offerings__sections", "offerings__term"
    ).all()

    def get_serializer_class(self):
        return CourseSerializer if self.action in ("retrieve", "create", "update", "partial_update") else CourseListSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        params = self.request.query_params
        if params.get("search"):
            term = params["search"]
            qs = qs.filter(Q(code__icontains=term) | Q(title__icontains=term) | Q(description__icontains=term))
        if params.get("department"):
            qs = qs.filter(department_id=params["department"])
        if params.get("term"):
            qs = qs.filter(offerings__term__code=params["term"]).distinct()
        if params.get("curriculum"):
            qs = qs.filter(curriculum_links__curriculum_version_id=params["curriculum"]).distinct()
        if params.get("category"):
            qs = qs.filter(curriculum_links__category=params["category"], curriculum_links__curriculum_version__is_active=True).distinct()
        if params.get("ordering"):
            allowed = {"code", "-code", "title", "-title", "units", "-units"}
            if params["ordering"] in allowed:
                qs = qs.order_by(params["ordering"])
        return qs

    def _snapshot(self, course, note="", actor=None):
        CourseVersion.objects.create(course=course, snapshot=course_snapshot(course), change_note=note, changed_by=actor)

    def perform_create(self, serializer):
        course = serializer.save()
        self._snapshot(course, "Initial version", self.request.user)
        record_audit(self.request.user, "course.create", "Course", course.pk, {"code": course.code})

    def perform_update(self, serializer):
        before = course_snapshot(serializer.instance)
        course = serializer.save()
        self._snapshot(course, "Previous version before update", self.request.user)
        record_audit(self.request.user, "course.update", "Course", course.pk, {"before": before})

    @action(detail=False, methods=["get"])
    def compare(self, request):
        codes = [c.strip() for c in request.query_params.get("codes", "").split(",") if c.strip()]
        courses = Course.objects.filter(code__in=codes).prefetch_related("prerequisite_links__prerequisite")
        return Response(CourseSerializer(courses, many=True).data)

    @action(detail=True, methods=["get"])
    def versions(self, request, pk=None):
        course = self.get_object()
        return Response(CourseVersionSerializer(course.versions.all(), many=True).data)


class CourseOfferingViewSet(CatalogReadAdminWriteMixin, viewsets.ModelViewSet):
    queryset = CourseOffering.objects.select_related("course", "term").prefetch_related("meetings", "sections").all()
    serializer_class = CourseOfferingSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.query_params.get("term"):
            qs = qs.filter(term_id=self.request.query_params["term"])
        if self.request.query_params.get("course"):
            qs = qs.filter(course_id=self.request.query_params["course"])
        return qs


class ClassMeetingViewSet(CatalogReadAdminWriteMixin, viewsets.ModelViewSet):
    queryset = ClassMeeting.objects.select_related("offering", "section").all()
    serializer_class = ClassMeetingSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.query_params.get("offering"):
            qs = qs.filter(offering_id=self.request.query_params["offering"])
        return qs


class CourseSectionViewSet(CatalogReadAdminWriteMixin, viewsets.ModelViewSet):
    queryset = CourseSection.objects.select_related("offering", "offering__course", "offering__term").all()
    serializer_class = CourseSectionSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.query_params.get("offering"):
            qs = qs.filter(offering_id=self.request.query_params["offering"])
        if self.request.query_params.get("course"):
            qs = qs.filter(offering__course_id=self.request.query_params["course"])
        if self.request.query_params.get("term"):
            qs = qs.filter(offering__term_id=self.request.query_params["term"])
        return qs


class PrerequisiteViewSet(CatalogReadAdminWriteMixin, viewsets.ModelViewSet):
    queryset = Prerequisite.objects.select_related("prerequisite").all()
    serializer_class = PrerequisiteSerializer


class CurriculumCourseViewSet(CatalogReadAdminWriteMixin, viewsets.ModelViewSet):
    queryset = CurriculumCourse.objects.select_related("course").all()
    serializer_class = CurriculumCourseSerializer


def import_catalog_payload(payload, actor=None):
    """Validate and import departments, courses, prerequisites, terms and offerings.

    The payload format is documented in docs/DATA_IMPORT_FORMAT.md. Returns a summary dict.
    """
    created = {"departments": 0, "courses": 0, "prerequisites": 0, "terms": 0, "offerings": 0, "meetings": 0}
    errors = []
    from apps.curriculum.models import Department

    with transaction.atomic():
        for dept in payload.get("departments", []):
            if not dept.get("code") or not dept.get("name"):
                errors.append(f"Department missing code/name: {dept}")
                continue
            _, was_created = Department.objects.update_or_create(
                code=dept["code"], defaults={"name": dept["name"], "description": dept.get("description", "")}
            )
            created["departments"] += int(was_created)

        for term in payload.get("terms", []):
            if not all(term.get(k) for k in ("code", "name", "kind", "start_date", "end_date")):
                errors.append(f"Term missing fields: {term.get('code', term)}")
                continue
            _, was_created = AcademicTerm.objects.update_or_create(
                code=term["code"],
                defaults={k: term[k] for k in ("name", "kind", "start_date", "end_date")} | {"is_current": term.get("is_current", False)},
            )
            created["terms"] += int(was_created)
            if term.get("is_current"):
                AcademicTerm.objects.exclude(pk=AcademicTerm.objects.get(code=term["code"]).pk).update(is_current=False)

        for c in payload.get("courses", []):
            required = ("code", "title", "department", "description", "units")
            missing = [k for k in required if c.get(k) in (None, "")]
            if missing:
                errors.append(f"Course {c.get('code', '?')} missing: {', '.join(missing)}")
                continue
            if not Department.objects.filter(pk=c["department"]).exists():
                errors.append(f"Course {c['code']}: unknown department {c['department']}")
                continue
            if c.get("is_verified") and not c.get("source_reference"):
                errors.append(f"Course {c['code']}: verified courses need a source_reference")
                continue
            defaults = {
                "title": c["title"],
                "department_id": c["department"],
                "description": c["description"],
                "units": c["units"],
                "learning_objectives": c.get("learning_objectives", []),
                "syllabus": c.get("syllabus", ""),
                "lecture_information": c.get("lecture_information", ""),
                "required_readings": c.get("required_readings", []),
                "assessment_structure": c.get("assessment_structure", ""),
                "lab_requirements": c.get("lab_requirements", ""),
                "difficulty": c.get("difficulty", ""),
                "source_reference": c.get("source_reference", "UNVERIFIED — REQUIRES ACADEMIC REVIEW"),
                "licence": c.get("licence", "Original Independent MIT content"),
                "content_origin": c.get("content_origin", "independent"),
                "is_verified": bool(c.get("is_verified", False)),
            }
            course, was_created = Course.objects.update_or_create(code=c["code"], defaults=defaults)
            if was_created:
                CourseVersion.objects.create(course=course, snapshot=course_snapshot(course), change_note="Imported", changed_by=actor)
            created["courses"] += int(was_created)

        for p in payload.get("prerequisites", []):
            if not Course.objects.filter(code=p.get("course")).exists() or not Course.objects.filter(code=p.get("prerequisite")).exists():
                errors.append(f"Prerequisite references unknown course: {p}")
                continue
            _, was_created = Prerequisite.objects.get_or_create(
                course_id=Course.objects.get(code=p["course"]).pk,
                prerequisite_id=Course.objects.get(code=p["prerequisite"]).pk,
                kind=p.get("kind", "prerequisite"),
                defaults={"note": p.get("note", "")},
            )
            created["prerequisites"] += int(was_created)

        for o in payload.get("offerings", []):
            course = Course.objects.filter(code=o.get("course")).first()
            term = AcademicTerm.objects.filter(code=o.get("term")).first()
            if not course or not term:
                errors.append(f"Offering references unknown course/term: {o}")
                continue
            offering, was_created = CourseOffering.objects.update_or_create(
                course=course, term=term, section=o.get("section", "1"),
                defaults={
                    "instructor_name": o.get("instructor_name", ""),
                    "modality": o.get("modality", "in_person"),
                    "capacity": o.get("capacity", 30),
                    "notes": o.get("notes", ""),
                },
            )
            created["offerings"] += int(was_created)
            for m in o.get("meetings", []):
                ClassMeeting.objects.get_or_create(
                    offering=offering, kind=m["kind"], day_of_week=m["day_of_week"],
                    start_time=m["start_time"], end_time=m["end_time"],
                    defaults={"location": m.get("location", ""), "online_url": m.get("online_url", ""), "notes": m.get("notes", "")},
                )
                created["meetings"] += 1

    record_audit(actor, "catalog.import", "Catalog", "", {"created": created, "errors": errors})
    return {"created": created, "errors": errors}


@api_view(["POST"])
@permission_classes([IsAdministrator])
def catalog_import(request):
    payload = request.data if isinstance(request.data, dict) else {}
    result = import_catalog_payload(payload, actor=request.user)
    status_code = 200 if not result["errors"] else 207
    return Response(result, status=status_code)
