from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import StudySessionViewSet, analytics

router = DefaultRouter()
router.register("study-sessions", StudySessionViewSet, basename="study-session")

urlpatterns = [path("analytics/", analytics, name="analytics")] + router.urls
