from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AuditLogViewSet,
    LoginView,
    MeView,
    NotificationViewSet,
    RefreshView,
    RegisterView,
    RoleListView,
    StudentProfileViewSet,
    UserViewSet,
)

router = DefaultRouter()
router.register("profile", StudentProfileViewSet, basename="profile")
router.register("users", UserViewSet, basename="user")
router.register("notifications", NotificationViewSet, basename="notification")
router.register("audit-logs", AuditLogViewSet, basename="audit-log")

urlpatterns = [
    path("auth/login/", LoginView.as_view(), name="login"),
    path("auth/refresh/", RefreshView.as_view(), name="refresh"),
    path("auth/register/", RegisterView.as_view(), name="register"),
    path("auth/me/", MeView.as_view(), name="me"),
    path("roles/", RoleListView.as_view(), name="roles"),
    path("", include(router.urls)),
]
