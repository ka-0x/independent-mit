from rest_framework import serializers, viewsets
from rest_framework.decorators import action, api_view
from rest_framework.response import Response

from apps.identity.permissions import IsAcademicStaff
from .models import LabExercise, LabSubmission
from .services import SUPPORTED_LANGUAGES, SandboxError, run_code, run_tests


class LabExerciseSerializer(serializers.ModelSerializer):
    course_code = serializers.CharField(source="course.code", read_only=True)
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)

    class Meta:
        model = LabExercise
        fields = ["id", "course", "course_code", "title", "description", "instructions", "language", "starter_code", "test_cases", "time_limit_seconds", "memory_limit_mb", "kind", "kind_label", "hardware_note", "order", "created_at"]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get("request")
        staff = request and request.user.has_role("administrator", "professor", "teaching_assistant", "laboratory_instructor")
        if not staff:
            data["test_cases"] = [{"name": t.get("name"), "stdin": t.get("stdin", "")} for t in (instance.test_cases or []) if not t.get("hidden")]
        return data


class LabSubmissionSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source="student.display_name", read_only=True)
    exercise_title = serializers.CharField(source="exercise.title", read_only=True)

    class Meta:
        model = LabSubmission
        fields = ["id", "exercise", "exercise_title", "student", "student_name", "code", "language", "passed", "tests_passed", "tests_total", "results", "compile_output", "runtime_ms", "created_at"]


class LabExerciseViewSet(viewsets.ModelViewSet):
    serializer_class = LabExerciseSerializer
    queryset = LabExercise.objects.select_related("course").all()

    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS") or self.action == "run":
            return super().get_permissions()
        return [IsAcademicStaff()]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.query_params.get("course"):
            qs = qs.filter(course_id=self.request.query_params["course"])
        if self.request.query_params.get("language"):
            qs = qs.filter(language=self.request.query_params["language"])
        return qs

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    @action(detail=True, methods=["post"])
    def run(self, request, pk=None):
        """Run code for this exercise in the sandbox, save the attempt, return test results."""
        exercise = self.get_object()
        code = request.data.get("code", "")
        if not code.strip():
            return Response({"detail": "No code provided."}, status=400)
        language = request.data.get("language") or exercise.language
        if language not in SUPPORTED_LANGUAGES:
            return Response({"detail": f"Unsupported language: {language}"}, status=400)
        try:
            return self._run_exercise(request, exercise, code, language)
        except SandboxError as exc:
            return Response({"detail": str(exc)}, status=403)

    def _run_exercise(self, request, exercise, code, language):
        if exercise.test_cases:
            results, meta = run_tests(code, language, exercise.test_cases, time_limit=exercise.time_limit_seconds, memory_mb=exercise.memory_limit_mb)
            passed = sum(1 for r in results if r["passed"])
            compile_output = ""
            first = results[0] if results else {}
            if first.get("error") == "Compilation failed." or (results and results[0].get("output") and not results[0].get("passed") and first.get("expected", "") == ""):
                compile_output = first.get("output", "")
            submission = LabSubmission.objects.create(
                exercise=exercise, student=request.user, code=code, language=language,
                passed=bool(results) and passed == len(results), tests_passed=passed, tests_total=len(results),
                results=[{"name": r["name"], "passed": r["passed"], "output": r.get("output", ""), "expected": r.get("expected", ""), "hidden": r.get("hidden", False), "runtime_ms": r.get("runtime_ms", 0)} for r in results],
                compile_output=compile_output, runtime_ms=max((r.get("runtime_ms", 0) for r in results), default=0),
            )
            return Response({"submission": LabSubmissionSerializer(submission).data})
        result = run_code(language, code, request.data.get("stdin", ""), time_limit=exercise.time_limit_seconds, memory_mb=exercise.memory_limit_mb)
        submission = LabSubmission.objects.create(
            exercise=exercise, student=request.user, code=code, language=language,
            passed=bool(result.get("ok")), tests_passed=0, tests_total=0,
            results=[{"name": "Run", "passed": bool(result.get("ok")), "output": result.get("stdout") or result.get("stderr") or result.get("error") or "", "runtime_ms": result.get("runtime_ms", 0)}],
            compile_output=result.get("stderr", "") if result.get("stage") == "compile" else "",
            runtime_ms=result.get("runtime_ms", 0),
        )
        return Response({"submission": LabSubmissionSerializer(submission).data})


class LabSubmissionViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = LabSubmissionSerializer

    def get_queryset(self):
        qs = LabSubmission.objects.select_related("exercise", "student")
        if not self.request.user.has_role("administrator", "professor", "teaching_assistant", "laboratory_instructor"):
            qs = qs.filter(student=self.request.user)
        if self.request.query_params.get("exercise"):
            qs = qs.filter(exercise_id=self.request.query_params["exercise"])
        return qs


@api_view(["POST"])
def run_playground(request):
    """Run arbitrary code in the sandbox without saving a submission (for experimentation)."""
    language = request.data.get("language", "python")
    code = request.data.get("code", "")
    if language not in SUPPORTED_LANGUAGES:
        return Response({"detail": f"Unsupported language: {language}"}, status=400)
    if len(code) > 100_000:
        return Response({"detail": "Code is too long."}, status=400)
    try:
        result = run_code(language, code, request.data.get("stdin", ""), time_limit=int(request.data.get("time_limit", 5)), memory_mb=int(request.data.get("memory_mb", 256)))
    except SandboxError as exc:
        return Response({"detail": str(exc)}, status=403)
    return Response(result)


@api_view(["GET"])
def lab_capabilities(request):
    import shutil

    from integrations.ai_providers.client import provider_status
    from apps.laboratories.services import _docker_available

    return Response({
        "languages": {lang: bool(shutil.which(tool)) if lang != "python" else True for lang, tool in [("python", None), ("c", "gcc"), ("cpp", "g++"), ("riscv", "riscv64-linux-gnu-gcc")]},
        "riscv_simulator": bool(shutil.which("qemu-riscv64")),
        "docker_backend": _docker_available(),
        "execution_backend": "docker" if _docker_available() else "local-rlimit",
        "execution_enabled": __import__("django.conf", fromlist=["settings"]).settings.LAB_EXECUTION_ENABLED,
        "ai": provider_status(),
    })
