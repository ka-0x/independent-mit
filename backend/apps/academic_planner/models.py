from django.conf import settings
from django.db import models


class AcademicPlan(models.Model):
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="academic_plans")
    name = models.CharField(max_length=150)
    programme = models.ForeignKey("curriculum.AcademicProgramme", null=True, blank=True, on_delete=models.SET_NULL, related_name="plans")
    curriculum_version = models.ForeignKey("curriculum.CurriculumVersion", null=True, blank=True, on_delete=models.SET_NULL, related_name="plans")
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return self.name


class PlanEntry(models.Model):
    class Status(models.TextChoices):
        PLANNED = "planned", "Planned"
        CURRENT = "current", "Current"
        COMPLETED = "completed", "Completed"

    plan = models.ForeignKey(AcademicPlan, on_delete=models.CASCADE, related_name="entries")
    term = models.ForeignKey("curriculum.AcademicTerm", on_delete=models.CASCADE, related_name="plan_entries")
    course = models.ForeignKey("catalog.Course", on_delete=models.CASCADE, related_name="plan_entries")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PLANNED)
    notes = models.CharField(max_length=255, blank=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["term__start_date", "sort_order", "course__code"]
        unique_together = [("plan", "term", "course")]
