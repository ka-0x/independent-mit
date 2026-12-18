from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .models import Notification, Role, StudentProfile, User


class RoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Role
        fields = ["slug", "name", "description"]


class UserSerializer(serializers.ModelSerializer):
    roles = serializers.SlugRelatedField(many=True, read_only=True, slug_field="slug")

    class Meta:
        model = User
        fields = ["id", "username", "email", "first_name", "last_name", "display_name", "roles", "is_active", "date_joined"]
        read_only_fields = ["id", "date_joined"]


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)
    password_confirm = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = User
        fields = ["username", "email", "password", "password_confirm", "first_name", "last_name", "display_name"]

    def validate(self, attrs):
        if attrs.get("password_confirm") not in (None, attrs["password"]):
            raise serializers.ValidationError({"password_confirm": "Passwords do not match."})
        try:
            validate_password(attrs["password"])
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": list(exc.messages)})
        return attrs

    def create(self, validated_data):
        validated_data.pop("password_confirm", None)
        password = validated_data.pop("password")
        # Self-registration always creates a STUDENT. Admin roles are assigned by an administrator.
        user = User.objects.create_user(password=password, **validated_data)
        role, _ = Role.objects.get_or_create(slug=Role.Slug.STUDENT, defaults={"name": "Student"})
        user.roles.add(role)
        StudentProfile.objects.create(user=user, student_number=f"IMIT-{user.pk:05d}")
        return user


class StudentProfileSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)
    display_name = serializers.CharField(source="user.display_name", read_only=True)
    roles = serializers.SlugRelatedField(source="user.roles", many=True, read_only=True, slug_field="slug")

    class Meta:
        model = StudentProfile
        fields = ["id", "user", "username", "display_name", "roles", "student_number", "programme", "entry_term", "bio", "theme"]
        read_only_fields = ["user", "student_number"]


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ["id", "title", "body", "category", "link", "read", "created_at"]
