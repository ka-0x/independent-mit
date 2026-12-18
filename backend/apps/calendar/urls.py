from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import CalendarEventViewSet, export_ics, import_ics, unified_events

router = DefaultRouter()
router.register("calendar-events", CalendarEventViewSet, basename="calendar-event")

urlpatterns = [
    path("calendar/events/", unified_events, name="calendar-events-unified"),
    path("calendar/export-ics/", export_ics, name="calendar-export-ics"),
    path("calendar/import-ics/", import_ics, name="calendar-import-ics"),
] + router.urls
