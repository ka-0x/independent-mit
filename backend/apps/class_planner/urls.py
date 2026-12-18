from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import TimetableEntryViewSet, TimetableViewSet, generate_schedules_view

router = DefaultRouter()
router.register("timetables", TimetableViewSet, basename="timetable")
router.register("timetable-entries", TimetableEntryViewSet, basename="timetable-entry")

urlpatterns = [path("timetables/generate-schedules/", generate_schedules_view, name="generate-schedules")] + router.urls
