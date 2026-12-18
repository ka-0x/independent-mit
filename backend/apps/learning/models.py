from django.conf import settings
from django.core.validators import FileExtensionValidator
from django.db import models


class Enrolment(models.Model):
    class Status(models.TextChoices):
        PLANNED = "planned", "Planned"
        REGISTERED = "registered", "Registered"
        COMPLETED = "completed", "Completed"
        DROPPED = "dropped", "Dropped"

    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="enrolments")
    offering = models.ForeignKey("catalog.CourseOffering", on_delete=models.CASCADE, related_name="enrolments")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.REGISTERED)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("student", "offering")]
        ordering = ["offering__course__code"]

    def __str__(self):
        return f"{self.student.username} — {self.offering}"


class CourseModule(models.Model):
    course = models.ForeignKey("catalog.Course", on_delete=models.CASCADE, related_name="modules")
    week_number = models.PositiveIntegerField(default=1)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    objectives = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["week_number", "id"]

    def __str__(self):
        return f"{self.course.code} Week {self.week_number}: {self.title}"


class Lecture(models.Model):
    course = models.ForeignKey("catalog.Course", on_delete=models.CASCADE, related_name="lectures")
    module = models.ForeignKey(CourseModule, null=True, blank=True, on_delete=models.SET_NULL, related_name="lectures")
    title = models.CharField(max_length=200)
    summary = models.TextField(blank=True)
    video_url = models.URLField(blank=True)
    notes_url = models.URLField(blank=True)
    transcript = models.TextField(blank=True)
    source_label = models.CharField(max_length=120, blank=True, default="Independent MIT lecture note")
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]


class Reading(models.Model):
    course = models.ForeignKey("catalog.Course", on_delete=models.CASCADE, related_name="readings")
    module = models.ForeignKey(CourseModule, null=True, blank=True, on_delete=models.SET_NULL, related_name="readings")
    title = models.CharField(max_length=200)
    resource_type = models.CharField(max_length=20, choices=[("textbook", "Textbook"), ("paper", "Paper"), ("notes", "Lecture notes"), ("web", "Web resource"), ("video", "Video")], default="notes")
    reference = models.CharField(max_length=255, blank=True)
    url = models.URLField(blank=True)
    required = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]


class LearningActivity(models.Model):
    class Kind(models.TextChoices):
        LECTURE = "lecture", "Lecture"
        READING = "reading", "Reading"
        RECITATION = "recitation", "Recitation"
        PRACTICE = "practice", "Practice"
        LAB = "lab", "Laboratory"
        ASSIGNMENT = "assignment", "Problem set"

    course = models.ForeignKey("catalog.Course", on_delete=models.CASCADE, related_name="activities")
    module = models.ForeignKey(CourseModule, null=True, blank=True, on_delete=models.SET_NULL, related_name="activities")
    title = models.CharField(max_length=200)
    kind = models.CharField(max_length=15, choices=Kind.choices)
    description = models.TextField(blank=True)
    estimated_minutes = models.PositiveIntegerField(default=30)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]


class ActivityCompletion(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="activity_completions")
    activity = models.ForeignKey(LearningActivity, on_delete=models.CASCADE, related_name="completions")
    completed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("user", "activity")]


class Resource(models.Model):
    class Kind(models.TextChoices):
        PDF = "pdf", "PDF"
        DOCUMENT = "document", "Document"
        IMAGE = "image", "Image"
        VIDEO = "video", "Video"
        LINK = "link", "Link"
        CODE = "code", "Code / notebook"

    course = models.ForeignKey("catalog.Course", on_delete=models.CASCADE, related_name="resources")
    module = models.ForeignKey(CourseModule, null=True, blank=True, on_delete=models.SET_NULL, related_name="resources")
    title = models.CharField(max_length=200)
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.LINK)
    file = models.FileField(upload_to="resources/%Y/%m/", blank=True, null=True)
    url = models.URLField(blank=True)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="uploaded_resources")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class CourseAnnouncement(models.Model):
    course = models.ForeignKey("catalog.Course", on_delete=models.CASCADE, related_name="announcements")
    title = models.CharField(max_length=200)
    body = models.TextField()
    author_name = models.CharField(max_length=120, default="Course staff")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
