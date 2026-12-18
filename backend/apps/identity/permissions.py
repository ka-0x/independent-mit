from rest_framework.permissions import BasePermission


class HasRole(BasePermission):
    """Allow access only to users holding one of `roles` (superusers always pass)."""

    roles = ()

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        return user.has_role(*self.roles)


class IsAdministrator(HasRole):
    roles = ("administrator",)


class IsStudent(HasRole):
    roles = ("student", "administrator")


class IsAcademicStaff(HasRole):
    """Staff who may author course content: professor, TA, lab instructor, admin."""
    roles = ("professor", "teaching_assistant", "laboratory_instructor", "grader", "administrator")


class IsGraderOrAdmin(HasRole):
    roles = ("grader", "professor", "administrator")


class IsOwnerOrAdmin(BasePermission):
    def has_object_permission(self, request, view, obj):
        user = request.user
        if user.is_superuser or user.has_role("administrator"):
            return True
        owner = getattr(obj, "user", None) or getattr(obj, "student", None) or getattr(obj, "author", None)
        return owner == user
