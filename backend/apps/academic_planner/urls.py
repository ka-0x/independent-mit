from rest_framework.routers import DefaultRouter

from .views import AcademicPlanViewSet, PlanEntryViewSet

router = DefaultRouter()
router.register("academic-plans", AcademicPlanViewSet, basename="academic-plan")
router.register("plan-entries", PlanEntryViewSet, basename="plan-entry")

urlpatterns = router.urls
