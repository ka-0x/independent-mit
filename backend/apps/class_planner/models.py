from django.conf import settings
from django.db import models


class Timetable(models.Model):
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="timetables")
    term = models.ForeignKey("curriculum.AcademicTerm", on_delete=models.CASCADE, related_name="timetables")
    name = models.CharField(max_length=150, default="My timetable")
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return f"{self.name} ({self.term.code})"


class TimetableEntry(models.Model):
    class Kind(models.TextChoices):
        LECTURE = "lecture", "Lecture"
        RECITATION = "recitation", "Recitation"
        LAB = "lab", "Laboratory"
        STUDY = "study", "Personal study session"
        EXAM = "exam", "Examination"
        OFFICE_HOURS = "office_hours", "Office hours"

    timetable = models.ForeignKey(Timetable, on_delete=models.CASCADE, related_name="entries")
    offering = models.ForeignKey("catalog.CourseOffering", null=True, blank=True, on_delete=models.CASCADE, related_name="timetable_entries")
    meeting = models.ForeignKey("catalog.ClassMeeting", null=True, blank=True, on_delete=models.SET_NULL, related_name="timetable_entries")
    course = models.ForeignKey("catalog.Course", null=True, blank=True, on_delete=models.SET_NULL, related_name="timetable_entries")
    kind = models.CharField(max_length=15, choices=Kind.choices)
    title = models.CharField(max_length=180)
    day_of_week = models.PositiveSmallIntegerField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    location = models.CharField(max_length=150, blank=True)
    online_url = models.URLField(blank=True)
    notes = models.CharField(max_length=255, blank=True)
    is_custom = models.BooleanField(default=False)

    class Meta:
        ordering = ["day_of_week", "start_time"]
        constraints = [
            models.CheckConstraint(condition=models.Q(end_time__gt=models.F("start_time")), name="timetable_entry_end_after_start"),
        ]
