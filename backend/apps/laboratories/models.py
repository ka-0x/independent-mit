from django.conf import settings
from django.db import models


class LabExercise(models.Model):
    class Kind(models.TextChoices):
        EXERCISE = "exercise", "Guided exercise"
        PROJECT = "project", "Programming project"
        SIMULATION = "simulation", "Simulation (when hardware is unavailable)"

    course = models.ForeignKey("catalog.Course", on_delete=models.CASCADE, related_name="lab_exercises")
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    instructions = models.TextField(blank=True)
    language = models.CharField(max_length=12, choices=[("python", "Python"), ("c", "C"), ("cpp", "C++"), ("riscv", "RISC-V assembly")], default="python")
    starter_code = models.TextField(blank=True)
    test_cases = models.JSONField(default=list, blank=True, help_text="[{name, stdin, expected, hidden, comparison}]")
    time_limit_seconds = models.PositiveIntegerField(default=5)
    memory_limit_mb = models.PositiveIntegerField(default=256)
    kind = models.CharField(max_length=12, choices=Kind.choices, default=Kind.EXERCISE)
    hardware_note = models.CharField(max_length=255, blank=True, help_text="Simulation note, e.g. for embedded labs when no board is available.")
    order = models.PositiveIntegerField(default=0)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="lab_exercises")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["course__code", "order", "id"]

    def __str__(self):
        return f"{self.course.code} — {self.title}"


class LabSubmission(models.Model):
    exercise = models.ForeignKey(LabExercise, on_delete=models.CASCADE, related_name="submissions")
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="lab_submissions")
    code = models.TextField()
    language = models.CharField(max_length=12)
    passed = models.BooleanField(default=False)
    tests_passed = models.PositiveIntegerField(default=0)
    tests_total = models.PositiveIntegerField(default=0)
    results = models.JSONField(default=list, blank=True)
    compile_output = models.TextField(blank=True)
    runtime_ms = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
