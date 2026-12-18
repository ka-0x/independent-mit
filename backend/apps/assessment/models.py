from django.conf import settings
from django.db import models


class Rubric(models.Model):
    course = models.ForeignKey("catalog.Course", on_delete=models.CASCADE, related_name="rubrics")
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["course__code", "title"]

    def __str__(self):
        return f"{self.course.code} — {self.title}"


class RubricCriterion(models.Model):
    class Kind(models.TextChoices):
        CORRECTNESS = "correctness", "Correctness"
        REASONING = "reasoning", "Reasoning"
        METHODOLOGY = "methodology", "Methodology"
        COMPLETENESS = "completeness", "Completeness"
        VALIDITY = "validity", "Mathematical validity"
        CODE_QUALITY = "code_quality", "Code quality"
        EFFICIENCY = "efficiency", "Efficiency"
        EDGE_CASES = "edge_cases", "Edge-case handling"

    rubric = models.ForeignKey(Rubric, on_delete=models.CASCADE, related_name="criteria")
    name = models.CharField(max_length=150)
    kind = models.CharField(max_length=20, choices=Kind.choices)
    description = models.CharField(max_length=400, blank=True)
    weight = models.DecimalField(max_digits=5, decimal_places=2, default=1)
    max_points = models.DecimalField(max_digits=6, decimal_places=2, default=10)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "id"]


class Assessment(models.Model):
    class Kind(models.TextChoices):
        PROBLEM_SET = "problem_set", "Problem set"
        PROOF = "proof", "Mathematical proof"
        PROGRAMMING = "programming", "Programming assignment"
        LAB_REPORT = "lab_report", "Laboratory report"
        WRITTEN = "written", "Written assignment"
        PROJECT = "project", "Project"
        QUIZ = "quiz", "Quiz"
        MIDTERM = "midterm", "Midterm examination"
        FINAL = "final", "Final examination"
        PRACTICAL = "practical", "Practical examination"

    class SubmissionType(models.TextChoices):
        PDF = "pdf", "PDF upload"
        CODE = "code", "Source code"
        ARCHIVE = "archive", "Project archive"
        TEXT = "text", "Written answer"

    course = models.ForeignKey("catalog.Course", on_delete=models.CASCADE, related_name="assessments")
    module = models.ForeignKey("learning.CourseModule", null=True, blank=True, on_delete=models.SET_NULL, related_name="assessments")
    title = models.CharField(max_length=200)
    kind = models.CharField(max_length=15, choices=Kind.choices)
    description = models.TextField(blank=True)
    instructions = models.TextField(blank=True)
    max_points = models.DecimalField(max_digits=6, decimal_places=2, default=100)
    due_at = models.DateTimeField(null=True, blank=True)
    available_from = models.DateTimeField(null=True, blank=True)
    exam_date = models.DateTimeField(null=True, blank=True, help_text="Scheduled examination start (exams only).")
    time_limit_minutes = models.PositiveIntegerField(null=True, blank=True)
    allow_late = models.BooleanField(default=True)
    late_penalty_percent = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    max_attempts = models.PositiveIntegerField(default=99)
    submission_types = models.JSONField(default=list, blank=True)
    rubric = models.ForeignKey(Rubric, null=True, blank=True, on_delete=models.SET_NULL, related_name="assessments")
    language = models.CharField(max_length=12, blank=True, help_text="Programming language for code assessments.")
    starter_code = models.TextField(blank=True)
    test_cases = models.JSONField(default=list, blank=True, help_text="[{name, stdin, expected, hidden, comparison}]")
    published = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="authored_assessments")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["due_at", "id"]
        indexes = [models.Index(fields=["course", "published"])]

    def __str__(self):
        return f"{self.course.code} {self.title}"


class Submission(models.Model):
    class Status(models.TextChoices):
        SUBMITTED = "submitted", "Submitted"
        GRADED = "graded", "Graded — awaiting finalization"
        FINALIZED = "finalized", "Finalized"
        RETURNED = "returned", "Returned for revision"

    assessment = models.ForeignKey(Assessment, on_delete=models.CASCADE, related_name="submissions")
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="submissions")
    attempt_number = models.PositiveIntegerField(default=1)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.SUBMITTED)
    submitted_at = models.DateTimeField(auto_now_add=True)
    is_late = models.BooleanField(default=False)
    code = models.TextField(blank=True)
    text_answer = models.TextField(blank=True)
    language = models.CharField(max_length=12, blank=True)
    note = models.CharField(max_length=400, blank=True)

    class Meta:
        ordering = ["-submitted_at"]
        unique_together = [("assessment", "student", "attempt_number")]


class SubmissionFile(models.Model):
    submission = models.ForeignKey(Submission, on_delete=models.CASCADE, related_name="files")
    file = models.FileField(upload_to="submissions/%Y/%m/")
    filename = models.CharField(max_length=255)
    size = models.PositiveIntegerField(default=0)
    kind = models.CharField(max_length=20, default="pdf")


class AutomatedTestResult(models.Model):
    submission = models.ForeignKey(Submission, on_delete=models.CASCADE, related_name="test_results")
    test_name = models.CharField(max_length=200)
    passed = models.BooleanField(default=False)
    output = models.TextField(blank=True)
    expected = models.CharField(max_length=400, blank=True)
    runtime_ms = models.PositiveIntegerField(default=0)
    hidden = models.BooleanField(default=False)
    order = models.PositiveIntegerField(default=0)


class Grade(models.Model):
    submission = models.OneToOneField(Submission, on_delete=models.CASCADE, related_name="grade")
    score = models.DecimalField(max_digits=7, decimal_places=2, default=0)
    max_points = models.DecimalField(max_digits=7, decimal_places=2, default=100)
    percentage = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    letter = models.CharField(max_length=5, blank=True)
    is_ai_assisted = models.BooleanField(default=False)
    ai_agent_name = models.CharField(max_length=120, blank=True)
    grading_mode = models.CharField(max_length=12, default="auto")
    graded_by_name = models.CharField(max_length=120, blank=True)
    graded_at = models.DateTimeField(auto_now_add=True)
    is_finalized = models.BooleanField(default=False)
    finalized_at = models.DateTimeField(null=True, blank=True)
    revision_count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-graded_at"]


class GradeComponent(models.Model):
    grade = models.ForeignKey(Grade, on_delete=models.CASCADE, related_name="components")
    criterion = models.ForeignKey(RubricCriterion, null=True, blank=True, on_delete=models.SET_NULL, related_name="components")
    name = models.CharField(max_length=150)
    kind = models.CharField(max_length=20, blank=True)
    points = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    max_points = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    comment = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]


class Feedback(models.Model):
    grade = models.ForeignKey(Grade, on_delete=models.CASCADE, related_name="feedback")
    body = models.TextField()
    author_name = models.CharField(max_length=120, default="Assessment Grader Agent")
    is_ai_generated = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]


class GradeRevision(models.Model):
    """Immutable snapshot of every grade change."""

    submission = models.ForeignKey(Submission, on_delete=models.CASCADE, related_name="revisions")
    previous = models.JSONField(default=dict)
    new = models.JSONField(default=dict)
    reason = models.CharField(max_length=300)
    changed_by_name = models.CharField(max_length=120, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class GradeReview(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        ACCEPTED = "accepted", "Accepted — grade revised"
        REJECTED = "rejected", "Rejected"

    submission = models.ForeignKey(Submission, on_delete=models.CASCADE, related_name="reviews")
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="grade_reviews")
    reason = models.TextField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN)
    resolution = models.TextField(blank=True)
    resolved_by_name = models.CharField(max_length=120, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class ExaminationSession(models.Model):
    class Status(models.TextChoices):
        IN_PROGRESS = "in_progress", "In progress"
        SUBMITTED = "submitted", "Submitted"
        EXPIRED = "expired", "Expired"

    assessment = models.ForeignKey(Assessment, on_delete=models.CASCADE, related_name="exam_sessions")
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="exam_sessions")
    attempt_number = models.PositiveIntegerField(default=1)
    started_at = models.DateTimeField(auto_now_add=True)
    ends_at = models.DateTimeField()
    submitted_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.IN_PROGRESS)
    submission = models.OneToOneField(Submission, null=True, blank=True, on_delete=models.SET_NULL, related_name="exam_session")
    rules_acknowledged = models.BooleanField(default=False)
