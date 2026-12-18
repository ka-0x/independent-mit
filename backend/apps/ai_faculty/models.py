from django.conf import settings
from django.db import models


class AIAgent(models.Model):
    """Configuration record for one academic AI agent. Agents never hold administrator rights."""

    slug = models.SlugField(primary_key=True)
    name = models.CharField(max_length=120)
    title = models.CharField(max_length=160)
    description = models.TextField(blank=True)
    role_slug = models.CharField(max_length=40, blank=True)
    system_prompt = models.TextField()
    model_provider = models.CharField(max_length=30, default="platform_default", help_text="platform_default or a provider name")
    model_name = models.CharField(max_length=80, blank=True, help_text="Overrides AI_MODEL for this agent when set.")
    temperature = models.FloatField(default=0.2)
    capabilities = models.JSONField(default=list, blank=True)
    is_enabled = models.BooleanField(default=True)
    permissions = models.JSONField(default=list, blank=True, help_text="Explicit data permissions for this agent.")

    class Meta:
        ordering = ["slug"]

    def __str__(self):
        return self.name


class AgentSession(models.Model):
    agent = models.ForeignKey(AIAgent, on_delete=models.CASCADE, related_name="sessions")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="agent_sessions")
    course = models.ForeignKey("catalog.Course", null=True, blank=True, on_delete=models.SET_NULL, related_name="agent_sessions")
    title = models.CharField(max_length=200, default="New session")
    context = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return f"{self.agent.name}: {self.title}"


class AgentMessage(models.Model):
    class Role(models.TextChoices):
        USER = "user", "Student"
        ASSISTANT = "assistant", "Agent"
        SYSTEM = "system", "System"

    session = models.ForeignKey(AgentSession, on_delete=models.CASCADE, related_name="messages")
    role = models.CharField(max_length=10, choices=Role.choices)
    content = models.TextField()
    citations = models.JSONField(default=list, blank=True)
    model_used = models.CharField(max_length=80, blank=True)
    mode = models.CharField(max_length=12, default="offline", help_text="external-model or offline-kb")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]


class KnowledgeSource(models.Model):
    """Course-specific knowledge the agents may cite. Content is original or legally usable material."""

    class Kind(models.TextChoices):
        SYLLABUS = "syllabus", "Syllabus"
        LECTURE = "lecture", "Lecture notes"
        TEXTBOOK = "textbook", "Textbook reference"
        NOTES = "notes", "Course notes"
        EXERCISE = "exercise", "Exercise"
        POLICY = "policy", "Assessment / course policy"

    course = models.ForeignKey("catalog.Course", null=True, blank=True, on_delete=models.CASCADE, related_name="knowledge_sources")
    title = models.CharField(max_length=200)
    kind = models.CharField(max_length=12, choices=Kind.choices, default=Kind.NOTES)
    content = models.TextField()
    source_reference = models.CharField(max_length=255, default="Original Independent MIT material")
    is_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["course__code", "title"]

    def __str__(self):
        return self.title
