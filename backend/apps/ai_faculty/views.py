from rest_framework import serializers, viewsets
from rest_framework.decorators import action, api_view
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from apps.identity.permissions import IsAcademicStaff
from integrations.ai_providers.client import provider_status
from .models import AgentMessage, AgentSession, AIAgent, KnowledgeSource
from .services import generate_reply, retrieve_sources


class AIAgentSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIAgent
        fields = ["slug", "name", "title", "description", "role_slug", "system_prompt", "model_provider", "model_name", "temperature", "capabilities", "is_enabled", "permissions"]


class AgentMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = AgentMessage
        fields = ["id", "role", "content", "citations", "model_used", "mode", "created_at"]


class AgentSessionSerializer(serializers.ModelSerializer):
    agent_slug = serializers.CharField(source="agent_id", read_only=True)
    agent_name = serializers.CharField(source="agent.name", read_only=True)
    course_code = serializers.CharField(source="course.code", read_only=True, default=None)
    messages = AgentMessageSerializer(many=True, read_only=True)

    class Meta:
        model = AgentSession
        fields = ["id", "agent", "agent_slug", "agent_name", "user", "course", "course_code", "title", "context", "messages", "created_at", "updated_at"]
        read_only_fields = ["user", "created_at", "updated_at"]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if self.context.get("hide_messages"):
            data.pop("messages", None)
        return data


class AIAgentViewSet(viewsets.ModelViewSet):
    queryset = AIAgent.objects.all()
    serializer_class = AIAgentSerializer

    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return super().get_permissions()
        return [IsAcademicStaff()]


class AgentSessionViewSet(viewsets.ModelViewSet):
    serializer_class = AgentSessionSerializer

    def get_queryset(self):
        return AgentSession.objects.filter(user=self.request.user).select_related("agent", "course").prefetch_related("messages")

    def perform_create(self, serializer):
        agent = serializer.validated_data["agent"]
        if not agent.is_enabled:
            raise PermissionDenied("This agent is disabled.")
        session = serializer.save(user=self.request.user)
        if not serializer.validated_data.get("title"):
            session.title = f"{agent.title}" + (f" — {session.course.code}" if session.course else "")
            session.save(update_fields=["title"])

    @action(detail=True, methods=["post"])
    def messages(self, request, pk=None):
        session = self.get_object()
        content = (request.data.get("content") or "").strip()
        if not content:
            return Response({"detail": "Message is empty."}, status=400)
        if len(content) > 8000:
            return Response({"detail": "Message is too long (8000 characters max)."}, status=400)
        reply = generate_reply(session, content)
        fresh = AgentMessage.objects.filter(session=session)
        return Response({"reply": AgentMessageSerializer(reply).data, "messages": AgentMessageSerializer(fresh, many=True).data}, status=201)


class KnowledgeSourceSerializer(serializers.ModelSerializer):
    course_code = serializers.CharField(source="course.code", read_only=True, default=None)
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)

    class Meta:
        model = KnowledgeSource
        fields = ["id", "course", "course_code", "title", "kind", "kind_label", "content", "source_reference", "is_verified", "created_at"]


class KnowledgeSourceViewSet(viewsets.ModelViewSet):
    serializer_class = KnowledgeSourceSerializer
    queryset = KnowledgeSource.objects.select_related("course").all()

    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return super().get_permissions()
        return [IsAcademicStaff()]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.query_params.get("course"):
            qs = qs.filter(course_id=self.request.query_params["course"])
        if self.request.query_params.get("search"):
            qs = qs.filter(title__icontains=self.request.query_params["search"])
        return qs


@api_view(["POST"])
def ask(request):
    """One-call convenience endpoint: POST {agent, message, course?, session?}."""
    user = request.user
    agent = AIAgent.objects.filter(pk=request.data.get("agent"), is_enabled=True).first()
    if not agent:
        return Response({"detail": "Unknown or disabled agent."}, status=404)
    message = (request.data.get("message") or "").strip()
    if not message:
        return Response({"detail": "Message is empty."}, status=400)
    session = None
    if request.data.get("session"):
        session = AgentSession.objects.filter(pk=request.data["session"], user=user).first()
    if session is None:
        session = AgentSession.objects.create(user=user, agent=agent, course_id=request.data.get("course") or None, title=f"{agent.title}"[:190])
    reply = generate_reply(session, message)
    fresh = AgentSession.objects.prefetch_related("messages").get(pk=session.pk)
    return Response({"session": AgentSessionSerializer(fresh).data, "reply": AgentMessageSerializer(reply).data}, status=201)


@api_view(["GET"])
def ai_status(request):
    data = provider_status()
    data["agents"] = list(AIAgent.objects.filter(is_enabled=True).values("slug", "name", "title", "capabilities"))
    return Response(data)


@api_view(["GET"])
def knowledge_search(request):
    course = None
    if request.query_params.get("course"):
        from apps.catalog.models import Course
        course = Course.objects.filter(pk=request.query_params["course"]).first()
    sources = retrieve_sources(course, request.query_params.get("q", ""), limit=int(request.query_params.get("limit", 5)))
    return Response({"sources": [{"title": s["title"], "kind": s["kind"], "reference": s["reference"], "score": round(s["score"], 2), "snippet": (s["text"] or "")[:400]} for s in sources]})
