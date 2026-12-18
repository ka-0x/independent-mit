from decimal import Decimal
from io import BytesIO

from django.http import HttpResponse
from django.utils import timezone
from rest_framework import serializers, viewsets
from rest_framework.decorators import action, api_view
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.identity.permissions import IsAcademicStaff, IsAdministrator
from .models import AcademicRecord, LearningOutcome, MasteryRecord, SemesterReport
from .services import build_semester_report


class AcademicRecordSerializer(serializers.ModelSerializer):
    course_code = serializers.CharField(source="course.code", read_only=True)
    course_title = serializers.CharField(source="course.title", read_only=True)
    units_from_course = serializers.DecimalField(source="course.units", max_digits=4, decimal_places=2, read_only=True)
    term_code = serializers.CharField(source="term.code", read_only=True)
    record_type_label = serializers.CharField(source="get_record_type_display", read_only=True)
    class Meta:
        model = AcademicRecord
        fields = ["id", "student", "course", "course_code", "course_title", "units", "units_from_course", "term", "term_code", "status", "score", "letter_grade", "record_type", "record_type_label", "source_reference", "note", "created_at", "updated_at"]
        read_only_fields = ["student", "created_at", "updated_at"]


class AcademicRecordViewSet(viewsets.ModelViewSet):
    serializer_class = AcademicRecordSerializer
    queryset = AcademicRecord.objects.select_related("course", "term").all()

    def get_queryset(self):
        qs = super().get_queryset()
        if not self.request.user.has_role("administrator", "academic_advisor"):
            qs = qs.filter(student=self.request.user)
        if self.request.query_params.get("status"):
            qs = qs.filter(status=self.request.query_params["status"])
        return qs

    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return super().get_permissions()
        if self.action == "create":
            # Students may record supplementary mastery results; all other record types are staff-only.
            return super().get_permissions()
        return [IsAdministrator()]

    def perform_create(self, serializer):
        from apps.identity.models import User

        user = self.request.user
        if user.has_role("administrator"):
            student = User.objects.filter(pk=self.request.data.get("student")).first()
            if student is None:
                raise ValidationError({"student": "Administrators must specify a valid student id."})
            serializer.save(student=student)
        else:
            if serializer.validated_data.get("record_type") != AcademicRecord.Type.SUPPLEMENTARY:
                raise PermissionDenied("Only supplementary mastery records can be added by a student. Staff enter all other results.")
            serializer.save(student=user, source_reference="Self-recorded supplementary mastery result (independent, not an official MIT grade)")

    def perform_destroy(self, instance):
        # Historical academic records are never deleted; use status changes instead.
        raise PermissionDenied("Academic records are permanent. Update the status instead of deleting.")


class LearningOutcomeSerializer(serializers.ModelSerializer):
    course_code = serializers.CharField(source="course.code", read_only=True)

    class Meta:
        model = LearningOutcome
        fields = ["id", "course", "course_code", "code", "description"]


class LearningOutcomeViewSet(viewsets.ModelViewSet):
    serializer_class = LearningOutcomeSerializer
    queryset = LearningOutcome.objects.select_related("course").all()

    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return super().get_permissions()
        return [IsAcademicStaff()]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.query_params.get("course"):
            qs = qs.filter(course_id=self.request.query_params["course"])
        return qs


class MasteryRecordSerializer(serializers.ModelSerializer):
    outcome_code = serializers.CharField(source="outcome.code", read_only=True)
    outcome_description = serializers.CharField(source="outcome.description", read_only=True)
    course_code = serializers.CharField(source="outcome.course.code", read_only=True)
    course_id = serializers.IntegerField(source="outcome.course_id", read_only=True)

    class Meta:
        model = MasteryRecord
        fields = ["id", "outcome", "outcome_code", "outcome_description", "course_code", "course_id", "score", "evidence", "assessments_counted", "updated_at"]


class MasteryRecordViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = MasteryRecordSerializer

    def get_queryset(self):
        qs = MasteryRecord.objects.select_related("outcome__course").filter(student=self.request.user)
        if self.request.query_params.get("course"):
            qs = qs.filter(outcome__course_id=self.request.query_params["course"])
        return qs


class SemesterReportSerializer(serializers.ModelSerializer):
    term_code = serializers.CharField(source="term.code", read_only=True)

    class Meta:
        model = SemesterReport
        fields = ["id", "term", "term_code", "summary", "narrative", "generated_at"]


class SemesterReportViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = SemesterReportSerializer

    def get_queryset(self):
        return SemesterReport.objects.filter(student=self.request.user).select_related("term")

    @action(detail=False, methods=["post"])
    def generate(self, request):
        from apps.curriculum.models import AcademicTerm

        term = AcademicTerm.objects.filter(pk=request.data.get("term")).first()
        if not term:
            return Response({"detail": "Provide a valid term id."}, status=400)
        report = build_semester_report(request.user, term)
        return Response(SemesterReportSerializer(report).data, status=201)


def transcript_payload(user):
    records = list(AcademicRecord.objects.filter(student=user).select_related("course", "term").order_by("term__start_date", "course__code"))
    profile = getattr(user, "profile", None)
    completed = [r for r in records if r.status == "completed"]
    graded = [r for r in completed if r.score is not None]
    total_units = sum(float(r.units) for r in completed)
    # Unit-weighted average over independent course completion records only.
    weighted = [r for r in graded if r.record_type == AcademicRecord.Type.COURSE_COMPLETION]
    avg = (
        round(sum(float(r.score) * float(r.units) for r in weighted) / sum(float(r.units) for r in weighted), 2)
        if weighted and sum(float(r.units) for r in weighted) else None
    )
    return {
        "student": {"name": user.display_name or user.get_full_name() or user.username, "student_number": profile.student_number if profile else None, "username": user.username},
        "programme": {"code": profile.programme.code, "name": profile.programme.name} if profile and profile.programme else None,
        "generated_at": timezone.now().isoformat(),
        "disclaimer": "INDEPENDENT MIT — This is an independent academic record. It is not an official MIT transcript, certificate, or grade report. Records are separated by origin: official published MIT assessment results (where the student holds them), independent AI-assisted assessments, independent examinations, and supplementary mastery assessments.",
        "records": AcademicRecordSerializer(records, many=True).data,
        "summary": {
            "total_courses_completed": len(completed),
            "total_units_completed": round(total_units, 2),
            "in_progress_courses": len([r for r in records if r.status == "in_progress"]),
            "independent_unit_weighted_average": avg,
            "by_record_type": {
                t: {"count": len([r for r in completed if r.record_type == t]), "units": round(sum(float(r.units) for r in completed if r.record_type == t), 2)}
                for t in AcademicRecord.Type.values
            },
        },
    }


@api_view(["GET"])
def transcript(request):
    return Response(transcript_payload(request.user))


@api_view(["GET"])
def transcript_pdf(request):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    data = transcript_payload(request.user)
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, topMargin=18 * mm, bottomMargin=18 * mm)
    styles = getSampleStyleSheet()
    story = [
        Paragraph("INDEPENDENT MIT", styles["Title"]),
        Paragraph("Independent Academic Transcript", styles["Heading2"]),
        Spacer(1, 6 * mm),
        Paragraph(f"Student: {data['student']['name']} ({data['student']['student_number'] or '—'})", styles["Normal"]),
        Paragraph(f"Programme: {data['programme']['name'] if data['programme'] else '—'}", styles["Normal"]),
        Paragraph(f"Generated: {data['generated_at'][:19].replace('T', ' ')} UTC", styles["Normal"]),
        Spacer(1, 5 * mm),
        Paragraph(data["disclaimer"], styles["Italic"]),
        Spacer(1, 6 * mm),
    ]
    rows = [["Term", "Course", "Title", "Units", "Score", "Grade", "Origin"]]
    for r in data["records"]:
        rows.append([r["term_code"] or "—", r["course_code"], r["course_title"][:38], f"{r['units']}", f"{r['score']}" if r["score"] is not None else "—", r["letter_grade"] or "—", r["record_type_label"][:30]])
    table = Table(rows, repeatRows=1, colWidths=[22 * mm, 22 * mm, 62 * mm, 12 * mm, 16 * mm, 14 * mm, 40 * mm])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#A31F34")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 7.5),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#cccccc")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F7F6F2")]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story += [table, Spacer(1, 5 * mm)]
    s = data["summary"]
    story.append(Paragraph(
        f"Completed courses: {s['total_courses_completed']} &nbsp; | &nbsp; Units completed: {s['total_units_completed']} &nbsp; | &nbsp; "
        f"Independent unit-weighted average: {s['independent_unit_weighted_average'] if s['independent_unit_weighted_average'] is not None else '—'}%",
        styles["Normal"],
    ))
    doc.build(story)
    resp = HttpResponse(buf.getvalue(), content_type="application/pdf")
    resp["Content-Disposition"] = 'attachment; filename="independent-mit-transcript.pdf"'
    return resp
