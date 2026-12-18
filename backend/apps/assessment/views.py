from datetime import timedelta

from django.conf import settings
from django.http import Http404
from django.utils import timezone
from rest_framework import serializers, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.identity.media import safe_download_response
from apps.identity.models import User, notify, record_audit
from apps.identity.permissions import IsAcademicStaff, IsGraderOrAdmin
from apps.laboratories.services import SandboxError, run_tests
from .grading import GradingError, finalize_grade, grade_submission
from .models import (
    Assessment, AutomatedTestResult, ExaminationSession, Feedback, Grade, GradeComponent,
    GradeReview, GradeRevision, Rubric, RubricCriterion, Submission, SubmissionFile,
)

ALLOWED_EXT = set(settings.ALLOWED_UPLOAD_EXTENSIONS)


def is_staff_user(user):
    return user.has_role("administrator", "professor", "teaching_assistant", "grader", "laboratory_instructor")


def safe_files(files):
    for f in files:
        if f.size > settings.MAX_UPLOAD_SIZE:
            raise ValidationError(f"{f.name} is larger than the {settings.MAX_UPLOAD_SIZE // (1024 * 1024)} MB upload limit.")
        ext = ("." + f.name.rsplit(".", 1)[-1].lower()) if "." in f.name else ""
        if ext not in ALLOWED_EXT:
            raise ValidationError(f"{f.name}: file type {ext or '(none)'} is not allowed.")
    return files


class RubricCriterionSerializer(serializers.ModelSerializer):
    class Meta:
        model = RubricCriterion
        fields = ["id", "rubric", "name", "kind", "description", "weight", "max_points", "sort_order"]


class RubricSerializer(serializers.ModelSerializer):
    criteria = RubricCriterionSerializer(many=True, read_only=True)
    course_code = serializers.CharField(source="course.code", read_only=True)

    class Meta:
        model = Rubric
        fields = ["id", "course", "course_code", "title", "description", "criteria"]


class AssessmentSerializer(serializers.ModelSerializer):
    course_code = serializers.CharField(source="course.code", read_only=True)
    course_title = serializers.CharField(source="course.title", read_only=True)
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)
    rubric_detail = RubricSerializer(source="rubric", read_only=True)
    test_count = serializers.SerializerMethodField()
    tests_public = serializers.SerializerMethodField()

    class Meta:
        model = Assessment
        fields = [
            "id", "course", "course_code", "course_title", "module", "title", "kind", "kind_label", "description",
            "instructions", "max_points", "due_at", "available_from", "exam_date", "time_limit_minutes",
            "allow_late", "late_penalty_percent", "max_attempts", "submission_types", "rubric", "rubric_detail",
            "language", "starter_code", "test_cases", "published", "created_at", "test_count", "tests_public",
        ]
        read_only_fields = ["created_by", "created_at"]

    def get_test_count(self, obj):
        return len(obj.test_cases or [])

    def get_tests_public(self, obj):
        request = self.context.get("request")
        staff = request and is_staff_user(request.user)
        tests = obj.test_cases or []
        if staff:
            return tests
        # Students see visible sample tests only; hidden tests stay hidden.
        return [{"name": t.get("name"), "stdin": t.get("stdin", "")} for t in tests if not t.get("hidden")]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get("request")
        if not (request and is_staff_user(request.user)):
            data.pop("test_cases", None)
        return data

    def validate(self, attrs):
        if attrs.get("kind") in ("midterm", "final", "quiz", "practical") and attrs.get("time_limit_minutes") is None:
            attrs["time_limit_minutes"] = attrs.get("time_limit_minutes") or 60
        return attrs

    def validate_test_cases(self, value):
        if not isinstance(value, list):
            raise serializers.ValidationError("test_cases must be a list.")
        for i, tc in enumerate(value):
            if not isinstance(tc, dict) or "expected" not in tc:
                raise serializers.ValidationError(f"Test case {i + 1} needs an 'expected' value.")
        return value


class AssessmentViewSet(viewsets.ModelViewSet):
    serializer_class = AssessmentSerializer
    queryset = Assessment.objects.select_related("course", "rubric").all()

    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS") or self.action == "submit":
            return super().get_permissions()
        return [IsAcademicStaff()]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.query_params.get("course"):
            qs = qs.filter(course_id=self.request.query_params["course"])
        if self.request.query_params.get("kind"):
            qs = qs.filter(kind=self.request.query_params["kind"])
        if self.request.query_params.get("exams") == "true":
            qs = qs.filter(kind__in=["midterm", "final", "quiz", "practical"])
        return qs

    def perform_create(self, serializer):
        a = serializer.save(created_by=self.request.user)
        record_audit(self.request.user, "assessment.create", "Assessment", a.pk, {"title": a.title, "course": a.course.code})
        student_ids = {sid for sid in a.course.offerings.values_list("enrolments__student", flat=True) if sid}
        for student in User.objects.filter(pk__in=student_ids):
            notify(student, f"New {a.get_kind_display()} in {a.course.code}", a.title, "assessment", f"/assignments/{a.id}")

    @action(detail=True, methods=["post"])
    def submit(self, request, pk=None):
        """Submit an attempt. Accepts multipart (files) or JSON {code, text_answer, note, explanation}."""
        assessment = self.get_object()
        if not assessment.published and not is_staff_user(request.user):
            return Response({"detail": "This assessment is not published."}, status=400)
        now = timezone.now()
        if assessment.available_from and now < assessment.available_from:
            return Response({"detail": "This assessment is not open yet."}, status=400)
        previous = Submission.objects.filter(assessment=assessment, student=request.user)
        attempt = previous.count() + 1
        if attempt > assessment.max_attempts:
            return Response({"detail": f"Maximum attempts reached ({assessment.max_attempts})."}, status=400)
        is_late = bool(assessment.due_at and now > assessment.due_at)
        if is_late and not assessment.allow_late:
            return Response({"detail": "The deadline has passed and late submissions are not allowed."}, status=400)

        exam_session = None
        if assessment.time_limit_minutes:
            exam_session = ExaminationSession.objects.filter(assessment=assessment, student=request.user, status="in_progress").order_by("-started_at").first()
            if not exam_session:
                return Response({"detail": "Start an examination session first."}, status=400)
            if now > exam_session.ends_at:
                exam_session.status = "expired"
                exam_session.save(update_fields=["status"])
                return Response({"detail": "Your examination session has expired."}, status=400)

        code = request.data.get("code", "") or ""
        text_answer = request.data.get("text_answer", "") or ""
        files = request.FILES.getlist("files")
        if files:
            safe_files(files)
        if not (code.strip() or text_answer.strip() or files):
            return Response({"detail": "Provide source code, a written answer, or at least one file."}, status=400)
        allowed = set(assessment.submission_types or [])
        if allowed:
            if code.strip() and "code" not in allowed:
                return Response({"detail": f"This assessment accepts: {', '.join(sorted(allowed))}."}, status=400)
            if text_answer.strip() and "text" not in allowed:
                return Response({"detail": f"This assessment accepts: {', '.join(sorted(allowed))}."}, status=400)

        submission = Submission.objects.create(
            assessment=assessment, student=request.user, attempt_number=attempt, is_late=is_late,
            code=code, text_answer=text_answer, language=request.data.get("language", assessment.language or ("python" if code else "")),
            note=request.data.get("note", "")[:400],
        )
        for f in files:
            SubmissionFile.objects.create(submission=submission, file=f, filename=f.name[:255], size=f.size, kind=request.data.get("file_kind", "pdf"))
        if exam_session:
            exam_session.status = "submitted"
            exam_session.submitted_at = now
            exam_session.submission = submission
            exam_session.save()

        # Run automated tests immediately for programming work (results are visible to the student).
        if assessment.test_cases and submission.code.strip():
            try:
                results, _meta = run_tests(submission.code, submission.language or "python", assessment.test_cases, time_limit=5, memory_mb=256)
            except SandboxError:
                # Code execution is disabled on this server (production setting).
                results = []
            for i, r in enumerate(results):
                AutomatedTestResult.objects.create(
                    submission=submission, test_name=r["name"], passed=r["passed"], output=r.get("output", "")[:8000],
                    expected=r.get("expected", "")[:400], runtime_ms=r.get("runtime_ms", 0), hidden=r.get("hidden", False), order=i,
                )

        record_audit(request.user, "submission.create", "Submission", submission.pk, {"assessment": assessment.pk, "attempt": attempt, "is_late": is_late})
        auto_graded = False
        auto_message = None
        if request.data.get("auto_grade", "true") not in ("false", "0", False):
            try:
                grade_submission(submission, mode="auto")
                auto_graded = True
            except GradingError as exc:
                auto_message = str(exc)
        return Response({"submission": submission_summary(submission, request.user), "auto_graded": auto_graded, "message": auto_message}, status=201)


class SubmissionFileSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()

    class Meta:
        model = SubmissionFile
        fields = ["id", "filename", "size", "kind", "url"]

    def get_url(self, obj):
        # Authenticated download endpoint; never expose the raw /media/ path.
        if not obj.file:
            return None
        path = f"/api/media/submissions/{obj.pk}/"
        request = self.context.get("request")
        return request.build_absolute_uri(path) if request else path


class TestResultSerializer(serializers.ModelSerializer):
    class Meta:
        model = AutomatedTestResult
        fields = ["id", "test_name", "passed", "output", "expected", "runtime_ms", "hidden", "order"]


class GradeComponentSerializer(serializers.ModelSerializer):
    class Meta:
        model = GradeComponent
        fields = ["id", "criterion", "name", "kind", "points", "max_points", "comment", "order"]


class FeedbackSerializer(serializers.ModelSerializer):
    class Meta:
        model = Feedback
        fields = ["id", "body", "author_name", "is_ai_generated", "created_at"]


class GradeSerializer(serializers.ModelSerializer):
    components = GradeComponentSerializer(many=True, read_only=True)
    feedback = FeedbackSerializer(many=True, read_only=True)

    class Meta:
        model = Grade
        fields = [
            "id", "score", "max_points", "percentage", "letter", "is_ai_assisted", "ai_agent_name", "grading_mode",
            "graded_by_name", "graded_at", "is_finalized", "finalized_at", "revision_count", "components", "feedback",
        ]


def submission_summary(submission, user):
    show_hidden = submission.student_id == user.pk and not is_staff_user(user)
    tests = submission.test_results.all()
    grade = getattr(submission, "grade", None)
    data = {
        "id": submission.id, "assessment": submission.assessment_id, "assessment_title": submission.assessment.title,
        "assessment_kind": submission.assessment.kind, "course_code": submission.assessment.course.code,
        "course_id": submission.assessment.course_id, "student": submission.student_id, "student_name": submission.student.display_name,
        "attempt_number": submission.attempt_number, "status": submission.status, "submitted_at": submission.submitted_at,
        "is_late": submission.is_late, "code": submission.code, "text_answer": submission.text_answer, "language": submission.language, "note": submission.note,
        "files": [{"id": f.id, "filename": f.filename, "size": f.size, "kind": f.kind, "url": f"/api/media/submissions/{f.pk}/"} for f in submission.files.all()],
        "test_results": TestResultSerializer(tests, many=True).data,
        "tests_passed": sum(1 for t in tests if t.passed), "tests_total": tests.count(),
        "grade": GradeSerializer(grade).data if grade else None,
        "due_at": submission.assessment.due_at, "max_points": float(submission.assessment.max_points),
        "is_exam": bool(submission.assessment.time_limit_minutes),
    }
    return data


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def download_submission_file(request, pk):
    """Authorised download for a submission attachment.

    Owner student, academic staff with the app's existing staff roles, or
    superuser/administrator. Other students are refused.
    """
    submission_file = SubmissionFile.objects.select_related("submission").filter(pk=pk).first()
    if submission_file is None:
        raise Http404("File not found.")
    user = request.user
    if not (user.is_superuser or submission_file.submission.student_id == user.pk or is_staff_user(user)):
        raise PermissionDenied("You do not have access to this file.")
    return safe_download_response(submission_file.file, submission_file.filename)


class SubmissionViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = serializers.Serializer  # replaced below

    def get_serializer_class(self):
        return SubmissionSerializer

    def get_queryset(self):
        qs = Submission.objects.select_related("assessment__course", "student", "grade").prefetch_related("files", "test_results", "grade__components", "grade__feedback")
        user = self.request.user
        if not is_staff_user(user):
            qs = qs.filter(student=user)
        if self.request.query_params.get("assessment"):
            qs = qs.filter(assessment_id=self.request.query_params["assessment"])
        if self.request.query_params.get("course"):
            qs = qs.filter(assessment__course_id=self.request.query_params["course"])
        if self.request.query_params.get("student"):
            qs = qs.filter(student_id=self.request.query_params["student"])
        return qs

    def get_object(self):
        obj = super().get_object()
        if not is_staff_user(self.request.user) and obj.student_id != self.request.user.pk:
            raise PermissionDenied("You can only view your own submissions.")
        return obj

    @action(detail=True, methods=["post"], permission_classes=[IsGraderOrAdmin])
    def grade(self, request, pk=None):
        submission = self.get_object()
        mode = request.data.get("mode", "auto")
        if mode == "revision" and submission.grade.is_finalized if getattr(submission, "grade", None) else False:
            mode = "auto"
        try:
            grade = grade_submission(
                submission, mode=mode, manual_scores=request.data.get("manual_scores"),
                feedback_text=request.data.get("feedback", ""), grader_name=request.data.get("grader_name", request.user.display_name),
                actor=request.user, reason=request.data.get("reason", ""),
            )
        except GradingError as exc:
            return Response({"detail": str(exc)}, status=400)
        if request.data.get("finalize"):
            grade = finalize_grade(submission, actor=request.user)
        return Response({"submission": submission_summary(submission, request.user)})

    @action(detail=True, methods=["post"], permission_classes=[IsGraderOrAdmin])
    def finalize(self, request, pk=None):
        submission = self.get_object()
        try:
            finalize_grade(submission, actor=request.user)
        except GradingError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response({"submission": submission_summary(submission, request.user)})

    @action(detail=True, methods=["post"])
    def review(self, request, pk=None):
        """Student requests a grade review."""
        submission = self.get_object()
        if submission.student_id != request.user.pk:
            raise PermissionDenied("Only the student may request a review.")
        if not getattr(submission, "grade", None):
            return Response({"detail": "This submission has not been graded yet."}, status=400)
        reason = (request.data.get("reason") or "").strip()
        if not reason:
            return Response({"detail": "Explain why you believe the grade should be reviewed."}, status=400)
        review = GradeReview.objects.create(submission=submission, student=request.user, reason=reason)
        record_audit(request.user, "grade.review_request", "Submission", submission.pk, {"reason": reason})
        return Response(GradeReviewSerializer(review).data, status=201)


class SubmissionSerializer(serializers.Serializer):
    """Lightweight wrapper so the viewset can use summary shape with permissions."""

    def to_representation(self, instance):
        return submission_summary(instance, self.context["request"].user)


class GradeReviewSerializer(serializers.ModelSerializer):
    course_code = serializers.CharField(source="submission.assessment.course.code", read_only=True)
    assessment_title = serializers.CharField(source="submission.assessment.title", read_only=True)
    student_name = serializers.CharField(source="student.display_name", read_only=True)

    class Meta:
        model = GradeReview
        fields = ["id", "submission", "student", "student_name", "course_code", "assessment_title", "reason", "status", "resolution", "resolved_by_name", "created_at", "resolved_at"]


class GradeReviewViewSet(viewsets.ModelViewSet):
    serializer_class = GradeReviewSerializer
    queryset = GradeReview.objects.select_related("submission__assessment__course", "student").all()

    def get_queryset(self):
        qs = super().get_queryset()
        if not is_staff_user(self.request.user):
            return qs.filter(student=self.request.user)
        return qs

    def get_permissions(self):
        if self.action in ("list", "retrieve", "create"):
            return super().get_permissions()
        return [IsGraderOrAdmin()]

    def create(self, request, *args, **kwargs):
        return Response({"detail": "Use POST /submissions/{id}/review/ to request a review."}, status=405)

    @action(detail=True, methods=["post"])
    def resolve(self, request, pk=None):
        review = self.get_object()
        if review.status != GradeReview.Status.OPEN:
            return Response({"detail": "This review is already resolved."}, status=400)
        decision = request.data.get("decision")
        if decision not in ("accept", "reject"):
            return Response({"detail": "decision must be 'accept' or 'reject'."}, status=400)
        review.resolution = request.data.get("resolution", "")
        review.resolved_by_name = request.user.display_name
        review.resolved_at = timezone.now()
        if decision == "reject":
            review.status = GradeReview.Status.REJECTED
            review.save()
            notify(review.student, f"Grade review closed: {review.submission.assessment.title}", review.resolution or "No change was made to the grade.", "assessment", "/grades")
            record_audit(request.user, "grade.review_reject", "Submission", review.submission_id, {"resolution": review.resolution})
            return Response(GradeReviewSerializer(review).data)
        # Accept: re-grade (manual scores, AI, or fresh auto grading) — old grade is kept in GradeRevision.
        try:
            if request.data.get("manual_scores"):
                grade_submission(review.submission, mode="manual", manual_scores=request.data["manual_scores"], feedback_text=request.data.get("feedback", ""), grader_name=request.user.display_name, actor=request.user, reason=f"Grade review: {review.reason[:200]}")
            elif request.data.get("regrade_mode") in ("ai", "auto"):
                grade_submission(review.submission, mode=request.data["regrade_mode"], feedback_text="", grader_name=request.user.display_name, actor=request.user, reason=f"Grade review: {review.reason[:200]}")
            else:
                return Response({"detail": "To accept a review, provide manual_scores or regrade_mode ('auto' or 'ai')."}, status=400)
            finalize_grade(review.submission, actor=request.user)
        except GradingError as exc:
            return Response({"detail": str(exc)}, status=400)
        review.status = GradeReview.Status.ACCEPTED
        review.save()
        notify(review.student, f"Grade revised: {review.submission.assessment.title}", review.resolution or "Your grade was revised after review.", "assessment", "/grades")
        record_audit(request.user, "grade.review_accept", "Submission", review.submission_id, {"resolution": review.resolution})
        return Response(GradeReviewSerializer(review).data)


class GradeRevisionSerializer(serializers.ModelSerializer):
    class Meta:
        model = GradeRevision
        fields = ["id", "submission", "previous", "new", "reason", "changed_by_name", "created_at"]


class RubricViewSet(viewsets.ModelViewSet):
    serializer_class = RubricSerializer
    queryset = Rubric.objects.prefetch_related("criteria").all()

    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return super().get_permissions()
        return [IsAcademicStaff()]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.query_params.get("course"):
            qs = qs.filter(course_id=self.request.query_params["course"])
        return qs


class RubricCriterionViewSet(viewsets.ModelViewSet):
    serializer_class = RubricCriterionSerializer
    queryset = RubricCriterion.objects.all()

    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return super().get_permissions()
        return [IsAcademicStaff()]


class ExaminationSessionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExaminationSession
        fields = ["id", "assessment", "student", "attempt_number", "started_at", "ends_at", "submitted_at", "status", "submission", "rules_acknowledged"]
        read_only_fields = ["student", "started_at", "ends_at"]


class ExaminationSessionViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ExaminationSessionSerializer
    queryset = ExaminationSession.objects.all()

    def get_queryset(self):
        qs = super().get_queryset()
        return qs if is_staff_user(self.request.user) else qs.filter(student=self.request.user)

    @action(detail=False, methods=["post"])
    def start(self, request):
        """Start a timed examination attempt. Enforces exam window and records the attempt."""
        assessment = Assessment.objects.filter(pk=request.data.get("assessment"), published=True).first()
        if not assessment or not assessment.time_limit_minutes:
            return Response({"detail": "This assessment is not a timed examination."}, status=400)
        if not request.data.get("rules_acknowledged"):
            return Response({"detail": "Acknowledge the examination rules before starting."}, status=400)
        now = timezone.now()
        if assessment.exam_date and now < assessment.exam_date - timedelta(minutes=15):
            return Response({"detail": f"This examination opens at {assessment.exam_date.isoformat()}."}, status=400)
        attempts = ExaminationSession.objects.filter(assessment=assessment, student=request.user, status__in=["submitted", "expired"]).count()
        if attempts >= assessment.max_attempts:
            return Response({"detail": "No examination attempts remain."}, status=400)
        active = ExaminationSession.objects.filter(assessment=assessment, student=request.user, status="in_progress").first()
        if active and now < active.ends_at:
            return Response(ExaminationSessionSerializer(active).data)
        if active:
            active.status = "expired"
            active.save(update_fields=["status"])
        session = ExaminationSession.objects.create(
            assessment=assessment, student=request.user, attempt_number=attempts + 1,
            ends_at=now + timedelta(minutes=assessment.time_limit_minutes), rules_acknowledged=True,
        )
        record_audit(request.user, "exam.start", "ExaminationSession", session.pk, {"assessment": assessment.pk})
        return Response(ExaminationSessionSerializer(session).data, status=201)
