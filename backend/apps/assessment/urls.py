from rest_framework.routers import DefaultRouter

from .views import (
    AssessmentViewSet, ExaminationSessionViewSet, GradeReviewViewSet, GradeRevisionSerializer,
    RubricCriterionViewSet, RubricViewSet, SubmissionViewSet, download_submission_file,
)
from rest_framework.decorators import api_view
from rest_framework.response import Response
from django.urls import path, include
from .models import GradeRevision

router = DefaultRouter()
router.register("assessments", AssessmentViewSet, basename="assessment")
router.register("submissions", SubmissionViewSet, basename="submission")
router.register("grade-reviews", GradeReviewViewSet, basename="grade-review")
router.register("rubrics", RubricViewSet, basename="rubric")
router.register("rubric-criteria", RubricCriterionViewSet, basename="rubric-criterion")
router.register("exam-sessions", ExaminationSessionViewSet, basename="exam-session")


@api_view(["GET"])
def my_grades(request):
    """Every graded submission of the student with grade detail, plus review status."""
    from .models import Submission
    from .views import submission_summary

    qs = Submission.objects.filter(student=request.user).exclude(grade__isnull=True).select_related("assessment__course", "student", "grade").prefetch_related("files", "test_results", "grade__components", "grade__feedback", "reviews").order_by("-graded_at" if False else "-submitted_at")
    data = []
    for s in qs:
        item = submission_summary(s, request.user)
        item["reviews"] = [{"id": r.id, "status": r.status, "reason": r.reason, "resolution": r.resolution, "created_at": r.created_at} for r in s.reviews.all()]
        data.append(item)
    return Response({"grades": data})


@api_view(["GET"])
def grade_revisions(request, submission_id):
    revisions = GradeRevision.objects.filter(submission_id=submission_id)
    if not request.user.has_role("administrator", "grader", "professor"):
        revisions = revisions.filter(submission__student=request.user)
    return Response(GradeRevisionSerializer(revisions, many=True).data)


urlpatterns = router.urls + [
    path("my-grades/", my_grades, name="my-grades"),
    path("submissions/<int:submission_id>/revisions/", grade_revisions, name="grade-revisions"),
    path("media/submissions/<int:pk>/", download_submission_file, name="media-submission-download"),
]
