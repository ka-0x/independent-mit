from django.conf import settings
from django.db import models


class StudySession(models.Model):
    """Time the student actually spent studying. Feeds workload comparison and analytics."""

    class Focus(models.TextChoices):
        LECTURE = "lecture", "Lecture"
        READING = "reading", "Reading"
        PROBLEM_SET = "problem_set", "Problem set"
        LAB = "lab", "Laboratory"
        REVISION = "revision", "Revision"
        EXAM_PREP = "exam_prep", "Exam preparation"
        OTHER = "other", "Other"

    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="study_sessions")
    course = models.ForeignKey("catalog.Course", null=True, blank=True, on_delete=models.SET_NULL, related_name="study_sessions")
    activity = models.ForeignKey("learning.LearningActivity", null=True, blank=True, on_delete=models.SET_NULL, related_name="study_sessions")
    started_at = models.DateTimeField()
    minutes = models.PositiveIntegerField()
    focus = models.CharField(max_length=15, choices=Focus.choices, default=Focus.OTHER)
    notes = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-started_at"]
