from rest_framework.routers import DefaultRouter

from .views import (
    AcademicProgrammeViewSet,
    AcademicTermViewSet,
    CurriculumVersionViewSet,
    DegreeRequirementViewSet,
    DepartmentViewSet,
    RequirementGroupViewSet,
)

router = DefaultRouter()
router.register("departments", DepartmentViewSet, basename="department")
router.register("terms", AcademicTermViewSet, basename="term")
router.register("programmes", AcademicProgrammeViewSet, basename="programme")
router.register("curriculum-versions", CurriculumVersionViewSet, basename="curriculum-version")
router.register("requirement-groups", RequirementGroupViewSet, basename="requirement-group")
router.register("degree-requirements", DegreeRequirementViewSet, basename="degree-requirement")

urlpatterns = router.urls
