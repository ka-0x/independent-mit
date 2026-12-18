from rest_framework import serializers

from .models import AcademicProgramme, AcademicTerm, CurriculumVersion, DegreeRequirement, Department, RequirementGroup


class DepartmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Department
        fields = ["code", "name", "description"]


class AcademicTermSerializer(serializers.ModelSerializer):
    class Meta:
        model = AcademicTerm
        fields = ["id", "code", "name", "kind", "start_date", "end_date", "is_current"]


class RequirementGroupSerializer(serializers.ModelSerializer):
    class Meta:
        model = RequirementGroup
        fields = ["id", "code", "name", "category", "min_units", "description", "sort_order"]


class DegreeRequirementSerializer(serializers.ModelSerializer):
    class Meta:
        model = DegreeRequirement
        fields = ["id", "group", "code", "label", "kind", "target_course_codes", "min_units", "min_count", "rules", "sort_order", "is_placeholder"]


class CurriculumVersionSerializer(serializers.ModelSerializer):
    groups = RequirementGroupSerializer(many=True, read_only=True)

    class Meta:
        model = CurriculumVersion
        fields = ["id", "programme", "version_code", "effective_year", "notes", "verification_status", "is_active", "groups"]


class AcademicProgrammeSerializer(serializers.ModelSerializer):
    versions = CurriculumVersionSerializer(many=True, read_only=True)

    class Meta:
        model = AcademicProgramme
        fields = ["id", "code", "name", "degree_type", "description", "source_reference", "is_active", "versions"]
