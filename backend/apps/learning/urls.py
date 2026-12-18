from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    AnnouncementViewSet, CourseModuleViewSet, EnrolmentViewSet, LearningActivityViewSet,
    LectureViewSet, ReadingViewSet, ResourceViewSet, course_workspace, download_resource, my_courses,
)

router = DefaultRouter()
router.register("enrolments", EnrolmentViewSet, basename="enrolment")
router.register("modules", CourseModuleViewSet, basename="module")
router.register("lectures", LectureViewSet, basename="lecture")
router.register("readings", ReadingViewSet, basename="reading")
router.register("activities", LearningActivityViewSet, basename="activity")
router.register("resources", ResourceViewSet, basename="resource")
router.register("announcements", AnnouncementViewSet, basename="announcement")

urlpatterns = [
    path("courses/<int:course_id>/workspace/", course_workspace, name="course-workspace"),
    path("my-courses/", my_courses, name="my-courses"),
    path("media/resources/<int:pk>/", download_resource, name="media-resource-download"),
] + router.urls
