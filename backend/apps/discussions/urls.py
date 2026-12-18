from rest_framework.routers import DefaultRouter

from .views import DiscussionMessageViewSet, DiscussionThreadViewSet, OfficeHourBookingViewSet, OfficeHourSlotViewSet

router = DefaultRouter()
router.register("discussion-threads", DiscussionThreadViewSet, basename="discussion-thread")
router.register("discussion-messages", DiscussionMessageViewSet, basename="discussion-message")
router.register("office-hour-slots", OfficeHourSlotViewSet, basename="office-hour-slot")
router.register("office-hour-bookings", OfficeHourBookingViewSet, basename="office-hour-booking")

urlpatterns = router.urls
