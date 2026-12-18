from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from apps.identity.permissions import IsAdministrator

from .models import AcademicProgramme, AcademicTerm, CurriculumVersion, DegreeRequirement, Department, RequirementGroup
from .serializers import (
    AcademicProgrammeSerializer,
    AcademicTermSerializer,
    CurriculumVersionSerializer,
    DegreeRequirementSerializer,
    DepartmentSerializer,
    RequirementGroupSerializer,
)


class AdminWriteMixin:
    """Any authenticated user may read; only administrators may write."""

    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [IsAuthenticated()]
        return [IsAdministrator()]


class DepartmentViewSet(AdminWriteMixin, viewsets.ModelViewSet):
    queryset = Department.objects.all()
    serializer_class = DepartmentSerializer


class AcademicTermViewSet(AdminWriteMixin, viewsets.ModelViewSet):
    queryset = AcademicTerm.objects.all()
    serializer_class = AcademicTermSerializer


class AcademicProgrammeViewSet(AdminWriteMixin, viewsets.ModelViewSet):
    queryset = AcademicProgramme.objects.prefetch_related("versions__groups").all()
    serializer_class = AcademicProgrammeSerializer


class CurriculumVersionViewSet(AdminWriteMixin, viewsets.ModelViewSet):
    queryset = CurriculumVersion.objects.prefetch_related("groups__requirements").all()
    serializer_class = CurriculumVersionSerializer


class RequirementGroupViewSet(AdminWriteMixin, viewsets.ModelViewSet):
    queryset = RequirementGroup.objects.all()
    serializer_class = RequirementGroupSerializer


class DegreeRequirementViewSet(AdminWriteMixin, viewsets.ModelViewSet):
    queryset = DegreeRequirement.objects.all()
    serializer_class = DegreeRequirementSerializer
