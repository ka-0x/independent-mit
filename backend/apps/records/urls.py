from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    AcademicRecordViewSet, LearningOutcomeViewSet, MasteryRecordViewSet,
    SemesterReportViewSet, transcript, transcript_pdf,
)

router = DefaultRouter()
router.register("academic-records", AcademicRecordViewSet, basename="academic-record")
router.register("learning-outcomes", LearningOutcomeViewSet, basename="learning-outcome")
router.register("mastery-records", MasteryRecordViewSet, basename="mastery-record")
router.register("semester-reports", SemesterReportViewSet, basename="semester-report")

urlpatterns = [
    path("transcript/", transcript, name="transcript"),
    path("transcript.pdf", transcript_pdf, name="transcript-pdf"),
] + router.urls
