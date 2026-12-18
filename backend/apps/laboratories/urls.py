from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import LabExerciseViewSet, LabSubmissionViewSet, lab_capabilities, run_playground

router = DefaultRouter()
router.register("lab-exercises", LabExerciseViewSet, basename="lab-exercise")
router.register("lab-submissions", LabSubmissionViewSet, basename="lab-submission")

urlpatterns = [
    path("lab/run/", run_playground, name="lab-run"),
    path("lab/capabilities/", lab_capabilities, name="lab-capabilities"),
] + router.urls
