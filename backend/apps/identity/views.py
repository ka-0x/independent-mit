from django.conf import settings
from django.db import transaction
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .models import AuditLog, Notification, Role, StudentProfile, User, record_audit
from .permissions import IsAdministrator
from .serializers import (
    NotificationSerializer,
    RegisterSerializer,
    RoleSerializer,
    StudentProfileSerializer,
    UserSerializer,
)


def _tokens_for(user):
    refresh = RefreshToken.for_user(user)
    return {"access": str(refresh.access_token), "refresh": str(refresh)}


class LoginView(TokenObtainPairView):
    """POST username + password -> JWT access/refresh + user payload."""

    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        if response.status_code == 200:
            user = User.objects.get(username=request.data.get("username"))
            response.data["user"] = UserSerializer(user).data
            record_audit(user, "auth.login", "User", user.pk)
        return response


class RefreshView(TokenRefreshView):
    pass


class RegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        if not getattr(settings, "ALLOW_PUBLIC_REGISTRATION", True):
            return Response(
                {"detail": "Public registration is disabled. Ask an administrator to create your account."},
                status=status.HTTP_403_FORBIDDEN,
            )
        return self._register(request)

    @transaction.atomic
    def _register(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        record_audit(user, "auth.register", "User", user.pk)
        return Response({"user": UserSerializer(user).data, **_tokens_for(user)}, status=status.HTTP_201_CREATED)


class MeView(APIView):
    def get(self, request):
        profile = getattr(request.user, "profile", None)
        return Response({
            "user": UserSerializer(request.user).data,
            "profile": StudentProfileSerializer(profile).data if profile else None,
        })


class StudentProfileViewSet(viewsets.ModelViewSet):
    serializer_class = StudentProfileSerializer
    queryset = StudentProfile.objects.select_related("user").all()

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.has_role("administrator"):
            return qs
        return qs.filter(user=self.request.user)

    @action(detail=False, methods=["get", "patch"])
    def me(self, request):
        profile, _ = StudentProfile.objects.get_or_create(user=request.user, defaults={"student_number": f"IMIT-{request.user.pk:05d}"})
        if request.method == "PATCH":
            serializer = self.get_serializer(profile, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(serializer.data)
        return Response(self.get_serializer(profile).data)


class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.prefetch_related("roles").all()
    serializer_class = UserSerializer
    permission_classes = [IsAdministrator]

    @action(detail=True, methods=["post"])
    def set_roles(self, request, pk=None):
        user = self.get_object()
        slugs = request.data.get("roles", [])
        roles = Role.objects.filter(slug__in=slugs)
        user.roles.set(roles)
        record_audit(request.user, "user.set_roles", "User", user.pk, {"roles": slugs})
        return Response(UserSerializer(user).data)


class RoleListView(APIView):
    def get(self, request):
        return Response(RoleSerializer(Role.objects.all(), many=True).data)


class NotificationViewSet(viewsets.ModelViewSet):
    serializer_class = NotificationSerializer
    queryset = Notification.objects.all()

    def get_queryset(self):
        return super().get_queryset().filter(user=self.request.user)

    @action(detail=True, methods=["post"])
    def mark_read(self, request, pk=None):
        obj = self.get_object()
        obj.read = True
        obj.save(update_fields=["read"])
        return Response(self.get_serializer(obj).data)

    @action(detail=False, methods=["post"])
    def mark_all_read(self, request):
        self.get_queryset().update(read=True)
        return Response({"ok": True})


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsAdministrator]
    queryset = AuditLog.objects.select_related("actor").all()
    serializer_class = None

    def get_serializer_class(self):
        from rest_framework import serializers

        class AuditSerializer(serializers.ModelSerializer):
            actor_name = serializers.CharField(source="actor.username", default="system")

            class Meta:
                model = AuditLog
                fields = ["id", "actor_name", "action", "entity_type", "entity_id", "detail", "created_at"]

        return AuditSerializer
