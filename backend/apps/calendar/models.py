from django.conf import settings
from django.db import models


class CalendarEvent(models.Model):
    """User-owned calendar events. Course events are derived from their source apps, not copied."""

    class Kind(models.TextChoices):
        STUDY = "study", "Personal study session"
        EXAM = "exam", "Examination"
        HOLIDAY = "holiday", "Holiday"
        MILESTONE = "milestone", "Academic milestone"
        PERSONAL = "personal", "Personal event"
        DEADLINE = "deadline", "Assignment deadline"
        OFFICE_HOURS = "office_hours", "Office hours"
        LECTURE = "lecture", "Lecture"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="calendar_events")
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    kind = models.CharField(max_length=15, choices=Kind.choices, default=Kind.PERSONAL)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    all_day = models.BooleanField(default=False)
    location = models.CharField(max_length=150, blank=True)
    course = models.ForeignKey("catalog.Course", null=True, blank=True, on_delete=models.SET_NULL, related_name="calendar_events")
    source = models.CharField(max_length=30, default="manual", help_text="manual | ics_import | timetable | icl")
    source_id = models.CharField(max_length=80, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["starts_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "source", "source_id"], condition=~models.Q(source_id=""), name="unique_calendar_source_event"),
        ]
