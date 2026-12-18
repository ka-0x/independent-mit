from decimal import Decimal

from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from apps.records.models import AcademicRecord
from .models import AcademicPlan, PlanEntry


class PlanEntrySerializer(serializers.ModelSerializer):
    course_code = serializers.CharField(source="course.code", read_only=True)
    course_title = serializers.CharField(source="course.title", read_only=True)
    units = serializers.DecimalField(source="course.units", max_digits=4, decimal_places=2, read_only=True)
    term_code = serializers.CharField(source="term.code", read_only=True)

    class Meta:
        model = PlanEntry
        fields = ["id", "plan", "term", "term_code", "course", "course_code", "course_title", "units", "status", "notes", "sort_order"]


class AcademicPlanSerializer(serializers.ModelSerializer):
    entries = PlanEntrySerializer(many=True, read_only=True)

    class Meta:
        model = AcademicPlan
        fields = ["id", "student", "name", "programme", "curriculum_version", "notes", "entries", "created_at", "updated_at"]
        read_only_fields = ["student"]


def plan_validation(plan):
    """Check prerequisite order and compute units per term for a plan."""
    entries = list(plan.entries.select_related("course", "term").prefetch_related("course__prerequisite_links__prerequisite"))
    completed_before = {}
    completed_records = AcademicRecord.objects.filter(student=plan.student, status="completed").select_related("term", "course")
    for r in completed_records:
        completed_before[r.course.code] = r.term.start_date if r.term else None

    terms = {}
    for e in entries:
        terms.setdefault(e.term_id, {"term_id": e.term_id, "code": e.term.code, "name": e.term.name, "kind": e.term.kind, "start_date": e.term.start_date, "entries": [], "units": 0.0})
        terms[e.term_id]["entries"].append(e)
        terms[e.term_id]["units"] += float(e.course.units)

    ordered = sorted(terms.values(), key=lambda t: t["start_date"])
    violations = []
    for idx, term in enumerate(ordered):
        taken_codes_in_term = {e.course.code for e in term["entries"]}
        for e in term["entries"]:
            for link in e.course.prerequisite_links.all():
                if link.kind != "prerequisite":
                    continue
                code = link.prerequisite.code
                ok = False
                if code in completed_before:
                    done_date = completed_before[code]
                    ok = done_date is None or done_date < term["start_date"]
                if not ok:
                    for prev in ordered[:idx]:
                        if any(pe.course.code == code for pe in prev["entries"]):
                            ok = True
                if not ok and link.kind == "prerequisite":
                    violations.append({
                        "course": e.course.code, "course_title": e.course.title,
                        "term": term["code"], "missing_prerequisite": code,
                        "prerequisite_title": link.prerequisite.title,
                        "message": f"{e.course.code} needs {code} ({link.prerequisite.title}) completed in an earlier term.",
                        "same_term_only": code in taken_codes_in_term,
                    })
    total_units = sum(t["units"] for t in ordered)
    return {
        "plan_id": plan.id,
        "terms": [{"term_id": t["term_id"], "code": t["code"], "name": t["name"], "kind": t["kind"], "units": t["units"], "courses": [{"code": e.course.code, "title": e.course.title, "units": float(e.course.units), "status": e.status} for e in t["entries"]]} for t in ordered],
        "total_units": total_units,
        "total_courses": len(entries),
        "violations": violations,
        "expected_completion_term": ordered[-1]["code"] if ordered else None,
    }


class AcademicPlanViewSet(viewsets.ModelViewSet):
    serializer_class = AcademicPlanSerializer

    def get_queryset(self):
        return AcademicPlan.objects.filter(student=self.request.user).prefetch_related("entries__course", "entries__term")

    def perform_create(self, serializer):
        plan = serializer.save(student=self.request.user)
        if plan.curriculum_version is None and plan.programme:
            plan.curriculum_version = plan.programme.versions.filter(is_active=True).first()
            plan.save(update_fields=["curriculum_version"])

    @action(detail=True, methods=["get"])
    def validation(self, request, pk=None):
        return Response(plan_validation(self.get_object()))

    @action(detail=True, methods=["post"])
    def duplicate(self, request, pk=None):
        source = self.get_object()
        clone = AcademicPlan.objects.create(student=request.user, name=request.data.get("name") or f"{source.name} (copy)", programme=source.programme, curriculum_version=source.curriculum_version, notes=source.notes)
        for e in source.entries.all():
            PlanEntry.objects.create(plan=clone, term=e.term, course=e.course, status=e.status, notes=e.notes, sort_order=e.sort_order)
        return Response(AcademicPlanSerializer(clone).data, status=201)


class PlanEntryViewSet(viewsets.ModelViewSet):
    serializer_class = PlanEntrySerializer

    def get_queryset(self):
        qs = PlanEntry.objects.filter(plan__student=self.request.user).select_related("course", "term")
        if self.request.query_params.get("plan"):
            qs = qs.filter(plan_id=self.request.query_params["plan"])
        return qs

    def perform_create(self, serializer):
        plan = serializer.validated_data["plan"]
        if plan.student_id != self.request.user.pk:
            raise PermissionDenied("You can only edit your own plans.")
        serializer.save()

    def perform_update(self, serializer):
        if serializer.instance.plan.student_id != self.request.user.pk:
            raise PermissionDenied("You can only edit your own plans.")
        serializer.save()
