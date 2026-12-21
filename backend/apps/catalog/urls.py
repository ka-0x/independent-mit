from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    ClassMeetingViewSet,
    CourseSectionViewSet,
    CourseOfferingViewSet,
    CourseViewSet,
    CurriculumCourseViewSet,
    PrerequisiteViewSet,
    catalog_import,
)

router = DefaultRouter()
router.register("courses", CourseViewSet, basename="course")
router.register("offerings", CourseOfferingViewSet, basename="offering")
router.register("meetings", ClassMeetingViewSet, basename="meeting")
router.register("sections", CourseSectionViewSet, basename="section")
router.register("prerequisites", PrerequisiteViewSet, basename="prerequisite")
router.register("curriculum-courses", CurriculumCourseViewSet, basename="curriculum-course")

urlpatterns = [path("catalog/import/", catalog_import, name="catalog-import")] + router.urls
