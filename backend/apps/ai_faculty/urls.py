from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    AgentSessionViewSet, AIAgentViewSet, KnowledgeSourceViewSet, ai_status, ask, knowledge_search,
)

router = DefaultRouter()
router.register("ai/agents", AIAgentViewSet, basename="ai-agent")
router.register("ai/sessions", AgentSessionViewSet, basename="ai-session")
router.register("knowledge-sources", KnowledgeSourceViewSet, basename="knowledge-source")

urlpatterns = [
    path("ai/ask/", ask, name="ai-ask"),
    path("ai/status/", ai_status, name="ai-status"),
    path("ai/knowledge-search/", knowledge_search, name="ai-knowledge-search"),
] + router.urls
