from django.conf import settings
from django.db import models


class Course(models.Model):
    code = models.CharField(max_length=20, unique=True)
    title = models.CharField(max_length=200)
    department = models.ForeignKey("curriculum.Department", on_delete=models.PROTECT, related_name="courses")
    description = models.TextField()
    units = models.DecimalField(max_digits=4, decimal_places=2, null=True, blank=True)
    units_status = models.CharField(
        max_length=12,
        choices=[
            ("known", "Known numeric units"),
            ("variable", "Variable units"),
            ("missing", "Missing units"),
            ("invalid", "Invalid upstream units"),
        ],
        default="known",
    )
    prerequisites_verified = models.BooleanField(default=False)
    learning_objectives = models.JSONField(default=list, blank=True)
    syllabus = models.TextField(blank=True)
    lecture_information = models.TextField(blank=True)
    required_readings = models.JSONField(default=list, blank=True)
    assessment_structure = models.TextField(blank=True)
    lab_requirements = models.TextField(blank=True)
    difficulty = models.CharField(max_length=60, blank=True)
    source_reference = models.CharField(max_length=255, default="UNVERIFIED — REQUIRES ACADEMIC REVIEW")
    licence = models.CharField(max_length=255, default="Original Independent MIT content")
    content_origin = models.CharField(
        max_length=20,
        choices=[("independent", "Independent original content"), ("mit_public", "Public MIT material (permitted use)"), ("unverified", "Unverified placeholder")],
        default="independent",
    )
    is_verified = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    external_source = models.CharField(max_length=40, blank=True, default="")
    external_id = models.CharField(max_length=80, blank=True, default="")
    external_url = models.URLField(blank=True, default="")
    prerequisite_text = models.TextField(blank=True, default="")
    last_synced_at = models.DateTimeField(null=True, blank=True)
    raw_metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["code"]
        indexes = [models.Index(fields=["department", "code"]), models.Index(fields=["external_source", "external_id"])]
        constraints = [models.UniqueConstraint(fields=["external_source", "external_id"], condition=~models.Q(external_source=""), name="unique_external_course")]

    updated_at = models.DateTimeField(auto_now=True)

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
    section = models.CharField(max_length=10, blank=True, default="")
    external_source = models.CharField(max_length=40, blank=True, default="")
    external_id = models.CharField(max_length=80, blank=True, default="")
    last_synced_at = models.DateTimeField(null=True, blank=True)
    instructor_name = models.CharField(max_length=200, blank=True)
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
        OTHER = "other", "Other"

    offering = models.ForeignKey(CourseOffering, on_delete=models.CASCADE, related_name="meetings")
    section = models.ForeignKey("CourseSection", null=True, blank=True, on_delete=models.SET_NULL, related_name="meetings")
    kind = models.CharField(max_length=15, choices=Kind.choices)
    day_of_week = models.PositiveSmallIntegerField(help_text="0=Monday … 6=Sunday")
    start_time = models.TimeField()
    end_time = models.TimeField()
    location = models.CharField(max_length=150, blank=True)
    online_url = models.URLField(blank=True)
    notes = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)
    last_synced_at = models.DateTimeField(null=True, blank=True)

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


class CatalogSyncRun(models.Model):
    class Status(models.TextChoices):
        RUNNING = "running", "Running"
        SUCCESS = "success", "Success"
        SUCCESS_WITH_SKIPS = "success_with_skips", "Success with skips"
        PARTIAL = "partial", "Partial"
        FAILED = "failed", "Failed"

    source_url = models.URLField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.RUNNING)
    term_code = models.CharField(max_length=20, blank=True)
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    counts = models.JSONField(default=dict, blank=True)
    errors = models.JSONField(default=list, blank=True)
    triggered_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ["-started_at"]


class CourseSection(models.Model):
    """A distinct section or meeting group belonging to a term-level course offering."""

    class Kind(models.TextChoices):
        LECTURE = "lecture", "Lecture"
        RECITATION = "recitation", "Recitation"
        LAB = "lab", "Laboratory"
        DESIGN = "design", "Design"
        OTHER = "other", "Other"

    offering = models.ForeignKey(CourseOffering, on_delete=models.CASCADE, related_name="sections")
    kind = models.CharField(max_length=15, choices=Kind.choices, default=Kind.OTHER)
    label = models.CharField(max_length=80, blank=True, default="")
    external_key = models.CharField(max_length=255, blank=True, default="")
    location = models.CharField(max_length=150, blank=True, default="")
    raw_schedule = models.CharField(max_length=255, blank=True, default="")
    last_synced_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["kind", "label"]
        constraints = [
            models.UniqueConstraint(
                fields=["offering", "kind", "external_key"],
                condition=~models.Q(external_key=""),
                name="unique_external_course_section",
            )
        ]
        indexes = [models.Index(fields=["offering", "kind"])]

    def __str__(self):
        return f"{self.offering} {self.kind} {self.label}".strip()


class CatalogSyncLock(models.Model):
    """Database-backed guard that prevents overlapping catalogue synchronization."""

    name = models.CharField(max_length=80, unique=True, default="catalog_sync")
    locked_at = models.DateTimeField(null=True, blank=True)
    locked_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    locked_token = models.CharField(max_length=64, blank=True, default="")

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name
