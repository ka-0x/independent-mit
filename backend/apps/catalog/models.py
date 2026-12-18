from django.conf import settings
from django.db import models


class Course(models.Model):
    code = models.CharField(max_length=20, unique=True)
    title = models.CharField(max_length=200)
    department = models.ForeignKey("curriculum.Department", on_delete=models.PROTECT, related_name="courses")
    description = models.TextField()
    units = models.DecimalField(max_digits=4, decimal_places=2)
    learning_objectives = models.JSONField(default=list, blank=True)
    syllabus = models.TextField(blank=True)
    lecture_information = models.TextField(blank=True)
    required_readings = models.JSONField(default=list, blank=True)
    assessment_structure = models.TextField(blank=True)
    lab_requirements = models.TextField(blank=True)
    difficulty = models.CharField(max_length=60, blank=True)
    source_reference = models.CharField(max_length=255, default="UNVERIFIED — REQUIRES ACADEMIC REVIEW")
    licence = models.CharField(max_length=120, default="Original Independent MIT content")
    content_origin = models.CharField(
        max_length=20,
        choices=[("independent", "Independent original content"), ("mit_public", "Public MIT material (permitted use)"), ("unverified", "Unverified placeholder")],
        default="independent",
    )
    is_verified = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["code"]
        indexes = [models.Index(fields=["department", "code"])]

    def __str__(self):
        return f"{self.code} {self.title}"


class CourseVersion(models.Model):
    """Historical snapshot of a course record. Written whenever a course is updated."""

    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="versions")
    snapshot = models.JSONField()
    change_note = models.CharField(max_length=255, blank=True)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class Prerequisite(models.Model):
    class Kind(models.TextChoices):
        PREREQUISITE = "prerequisite", "Prerequisite"
        COREQUISITE = "corequisite", "Corequisite"

    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="prerequisite_links")
    prerequisite = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="required_by")
    kind = models.CharField(max_length=15, choices=Kind.choices, default=Kind.PREREQUISITE)
    note = models.CharField(max_length=255, blank=True)

    class Meta:
        unique_together = [("course", "prerequisite", "kind")]


class CourseOffering(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="offerings")
    term = models.ForeignKey("curriculum.AcademicTerm", on_delete=models.CASCADE, related_name="offerings")
    section = models.CharField(max_length=10, default="1")
    instructor_name = models.CharField(max_length=150, blank=True)
    modality = models.CharField(max_length=20, choices=[("in_person", "In person"), ("hybrid", "Hybrid"), ("online", "Online"), ("async", "Asynchronous self-study")], default="in_person")
    capacity = models.PositiveIntegerField(default=30)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["course__code", "section"]
        unique_together = [("course", "term", "section")]

    def __str__(self):
        return f"{self.course.code} §{self.section} ({self.term.code})"


class ClassMeeting(models.Model):
    class Kind(models.TextChoices):
        LECTURE = "lecture", "Lecture"
        RECITATION = "recitation", "Recitation"
        LAB = "lab", "Laboratory"
        EXAM = "exam", "Examination"

    offering = models.ForeignKey(CourseOffering, on_delete=models.CASCADE, related_name="meetings")
    kind = models.CharField(max_length=15, choices=Kind.choices)
    day_of_week = models.PositiveSmallIntegerField(help_text="0=Monday … 6=Sunday")
    start_time = models.TimeField()
    end_time = models.TimeField()
    location = models.CharField(max_length=150, blank=True)
    online_url = models.URLField(blank=True)
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["day_of_week", "start_time"]

    def __str__(self):
        return f"{self.offering} {self.kind} day {self.day_of_week} {self.start_time}"


class CurriculumCourse(models.Model):
    curriculum_version = models.ForeignKey("curriculum.CurriculumVersion", on_delete=models.CASCADE, related_name="course_links")
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="curriculum_links")
    category = models.CharField(max_length=25, choices=[("mandatory", "Mandatory"), ("restricted_elective", "Restricted elective"), ("free_elective", "Free elective"), ("supplementary", "Supplementary")], default="mandatory")
    is_required = models.BooleanField(default=True)

    class Meta:
        unique_together = [("curriculum_version", "course")]
