from django.contrib.auth.models import AbstractUser
from django.db import models


class Role(models.Model):
    """RBAC role. One student exists today, but every endpoint checks roles."""

    class Slug(models.TextChoices):
        STUDENT = "student", "Student"
        PROFESSOR = "professor", "Professor"
        TEACHING_ASSISTANT = "teaching_assistant", "Teaching Assistant"
        GRADER = "grader", "Grader"
        LABORATORY_INSTRUCTOR = "laboratory_instructor", "Laboratory Instructor"
        ACADEMIC_ADVISOR = "academic_advisor", "Academic Advisor"
        ADMINISTRATOR = "administrator", "Administrator"
        AI_AGENT = "ai_agent", "AI Agent"

    slug = models.SlugField(primary_key=True)
    name = models.CharField(max_length=80)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["slug"]

    def __str__(self):
        return self.name


class User(AbstractUser):
    display_name = models.CharField(max_length=150, blank=True)
    roles = models.ManyToManyField(Role, related_name="users", blank=True)

    @property
    def role_slugs(self):
        return set(self.roles.values_list("slug", flat=True))

    def has_role(self, *slugs):
        return self.is_superuser or bool(self.role_slugs.intersection(slugs))

    def save(self, *args, **kwargs):
        if not self.display_name:
            self.display_name = self.get_full_name() or self.username
        super().save(*args, **kwargs)


class StudentProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    student_number = models.CharField(max_length=20, unique=True)
    programme = models.ForeignKey("curriculum.AcademicProgramme", null=True, blank=True, on_delete=models.SET_NULL, related_name="students")
    entry_term = models.ForeignKey("curriculum.AcademicTerm", null=True, blank=True, on_delete=models.SET_NULL, related_name="entering_students")
    bio = models.TextField(blank=True)
    theme = models.CharField(max_length=10, default="light", choices=[("light", "Light"), ("dark", "Dark")])

    def __str__(self):
        return f"{self.student_number} — {self.user.username}"


class AuditLog(models.Model):
    actor = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="audit_logs")
    action = models.CharField(max_length=80, db_index=True)
    entity_type = models.CharField(max_length=60, blank=True)
    entity_id = models.CharField(max_length=60, blank=True)
    detail = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class Notification(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="notifications")
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    category = models.CharField(max_length=30, default="general")
    link = models.CharField(max_length=255, blank=True)
    read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


def record_audit(actor, action, entity_type="", entity_id="", detail=None):
    """Append-only audit trail for sensitive academic operations."""
    return AuditLog.objects.create(
        actor=actor if getattr(actor, "pk", None) else None,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id or ""),
        detail=detail or {},
    )


def notify(user, title, body="", category="general", link=""):
    if user is None:
        return None
    return Notification.objects.create(user=user, title=title, body=body, category=category, link=link)
