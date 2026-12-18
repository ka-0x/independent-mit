from django.conf import settings
from django.db import models


class AcademicRecord(models.Model):
    """Authoritative academic history. Every record states where its result came from."""

    class Type(models.TextChoices):
        OFFICIAL_PUBLISHED = "official_published_mil", "Officially published MIT assessment result (external, where applicable)"
        AI_ASSISTED = "independent_ai_assisted", "Independent AI-assisted assessment"
        INDEPENDENT_EXAM = "independent_exam", "Independent examination"
        SUPPLEMENTARY = "supplementary_mastery", "Supplementary mastery assessment"
        COURSE_COMPLETION = "course_completion", "Independent course completion"

    class Status(models.TextChoices):
        PLANNED = "planned", "Planned"
        IN_PROGRESS = "in_progress", "In progress"
        COMPLETED = "completed", "Completed"
        WITHDRAWN = "withdrawn", "Withdrawn"

    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="academic_records")
    course = models.ForeignKey("catalog.Course", on_delete=models.PROTECT, related_name="academic_records")
    term = models.ForeignKey("curriculum.AcademicTerm", null=True, blank=True, on_delete=models.SET_NULL, related_name="academic_records")
    enrolment = models.ForeignKey("learning.Enrolment", null=True, blank=True, on_delete=models.SET_NULL, related_name="records")
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.COMPLETED)
    score = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True, help_text="Percentage 0–100")
    letter_grade = models.CharField(max_length=5, blank=True)
    units = models.DecimalField(max_digits=4, decimal_places=2)
    record_type = models.CharField(max_length=30, choices=Type.choices, default=Type.COURSE_COMPLETION)
    source_reference = models.CharField(max_length=255, blank=True)
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["term__start_date", "course__code"]
        indexes = [models.Index(fields=["student", "status"])]
        constraints = [
            models.UniqueConstraint(fields=["student", "course", "record_type", "term"], name="unique_record_per_term_type", nulls_distinct=False)
        ]

    def __str__(self):
        return f"{self.student.username} {self.course.code} {self.status}"


class SemesterReport(models.Model):
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="semester_reports")
    term = models.ForeignKey("curriculum.AcademicTerm", on_delete=models.CASCADE, related_name="semester_reports")
    summary = models.JSONField(default=dict)
    narrative = models.TextField(blank=True)
    generated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-generated_at"]


class LearningOutcome(models.Model):
    course = models.ForeignKey("catalog.Course", on_delete=models.CASCADE, related_name="outcomes")
    code = models.CharField(max_length=20)
    description = models.TextField()

    class Meta:
        unique_together = [("course", "code")]
        ordering = ["course__code", "code"]


class MasteryRecord(models.Model):
    """Mastery is inferred from assessment evidence — never from lecture completion alone."""

    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="mastery_records")
    outcome = models.ForeignKey(LearningOutcome, on_delete=models.CASCADE, related_name="mastery_records")
    score = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    evidence = models.JSONField(default=list, blank=True)
    assessments_counted = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("student", "outcome")]
