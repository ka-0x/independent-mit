from django.db import models


class Department(models.Model):
    code = models.CharField(max_length=12, primary_key=True)
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} — {self.name}"


class AcademicProgramme(models.Model):
    code = models.CharField(max_length=30, unique=True)
    name = models.CharField(max_length=200)
    degree_type = models.CharField(max_length=80, default="Independent Programme")
    description = models.TextField(blank=True)
    source_reference = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return self.name


class CurriculumVersion(models.Model):
    programme = models.ForeignKey(AcademicProgramme, on_delete=models.CASCADE, related_name="versions")
    version_code = models.CharField(max_length=30)
    effective_year = models.CharField(max_length=20)
    notes = models.TextField(blank=True)
    verification_status = models.CharField(max_length=40, default="UNVERIFIED — REQUIRES ACADEMIC REVIEW")
    is_active = models.BooleanField(default=False)

    class Meta:
        ordering = ["-effective_year", "version_code"]
        unique_together = [("programme", "version_code")]

    def __str__(self):
        return f"{self.programme.code} v{self.version_code}"


class RequirementGroup(models.Model):
    class Category(models.TextChoices):
        MANDATORY = "mandatory", "Mandatory Major Requirement"
        INSTITUTE = "institute", "Institute-Wide Requirement"
        RESTRICTED_ELECTIVE = "restricted_elective", "Restricted Elective"
        FREE_ELECTIVE = "free_elective", "Free Elective"
        SUPPLEMENTARY = "supplementary", "Supplementary Study (Outside Formal Major)"

    curriculum_version = models.ForeignKey(CurriculumVersion, on_delete=models.CASCADE, related_name="groups")
    code = models.CharField(max_length=30)
    name = models.CharField(max_length=200)
    category = models.CharField(max_length=25, choices=Category.choices)
    min_units = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    description = models.TextField(blank=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "code"]
        unique_together = [("curriculum_version", "code")]

    def __str__(self):
        return f"{self.code} {self.name}"


class DegreeRequirement(models.Model):
    class Kind(models.TextChoices):
        ALL_COURSES = "all_courses", "Complete every listed course"
        ANY_COURSE = "any_course", "Complete one of the listed courses"
        UNITS_FROM_SET = "units_from_set", "Earn units from a course set"
        ELECTIVE_UNITS = "elective_units", "Earn elective units"
        TOTAL_UNITS = "total_units", "Earn total units"

    group = models.ForeignKey(RequirementGroup, on_delete=models.CASCADE, related_name="requirements")
    code = models.CharField(max_length=40)
    label = models.CharField(max_length=250)
    kind = models.CharField(max_length=20, choices=Kind.choices)
    target_course_codes = models.JSONField(default=list, blank=True)
    min_units = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    min_count = models.PositiveIntegerField(default=1)
    rules = models.JSONField(default=dict, blank=True, help_text="Extra machine-readable rules, e.g. {'min_grade': 60}")
    sort_order = models.PositiveIntegerField(default=0)
    is_placeholder = models.BooleanField(default=False)

    class Meta:
        ordering = ["sort_order", "code"]
        unique_together = [("group", "code")]

    def __str__(self):
        return f"{self.code} — {self.label}"


class AcademicTerm(models.Model):
    class Kind(models.TextChoices):
        FALL = "fall", "Fall"
        IAP = "iap", "IAP"
        SPRING = "spring", "Spring"
        SUMMER = "summer", "Summer"

    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=100)
    kind = models.CharField(max_length=10, choices=Kind.choices)
    start_date = models.DateField()
    end_date = models.DateField()
    is_current = models.BooleanField(default=False)

    class Meta:
        ordering = ["start_date"]

    def __str__(self):
        return self.code
