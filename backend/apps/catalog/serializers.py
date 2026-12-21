from rest_framework import serializers

from .models import ClassMeeting, Course, CourseOffering, CourseSection, CourseVersion, CurriculumCourse, Prerequisite


class ClassMeetingSerializer(serializers.ModelSerializer):
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)

    class Meta:
        model = ClassMeeting
        fields = ["id", "offering", "section", "kind", "kind_label", "day_of_week", "start_time", "end_time", "location", "online_url", "notes", "is_active"]

    def validate(self, attrs):
        start = attrs.get("start_time") or getattr(self.instance, "start_time", None)
        end = attrs.get("end_time") or getattr(self.instance, "end_time", None)
        if start and end and end <= start:
            raise serializers.ValidationError({"end_time": "End time must be after start time."})
        return attrs



class CourseSectionSerializer(serializers.ModelSerializer):
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)
    meeting_count = serializers.IntegerField(source="meetings.count", read_only=True)

    class Meta:
        model = CourseSection
        fields = ["id", "offering", "kind", "kind_label", "label", "location", "raw_schedule", "external_key", "last_synced_at", "meeting_count"]


class CourseOfferingSerializer(serializers.ModelSerializer):
    term_code = serializers.CharField(source="term.code", read_only=True)
    course_code = serializers.CharField(source="course.code", read_only=True)
    course_title = serializers.CharField(source="course.title", read_only=True)
    units = serializers.DecimalField(source="course.units", max_digits=4, decimal_places=2, read_only=True)
    meetings = ClassMeetingSerializer(many=True, read_only=True)
    sections = CourseSectionSerializer(many=True, read_only=True)

    class Meta:
        model = CourseOffering
        fields = ["id", "course", "course_code", "course_title", "units", "term", "term_code", "section", "instructor_name", "modality", "capacity", "notes", "external_source", "external_id", "last_synced_at", "meetings", "sections"]


class PrerequisiteSerializer(serializers.ModelSerializer):
    prerequisite_code = serializers.CharField(source="prerequisite.code", read_only=True)
    prerequisite_title = serializers.CharField(source="prerequisite.title", read_only=True)

    class Meta:
        model = Prerequisite
        fields = ["id", "course", "prerequisite", "prerequisite_code", "prerequisite_title", "kind", "note"]


class CurriculumCourseSerializer(serializers.ModelSerializer):
    course_code = serializers.CharField(source="course.code", read_only=True)
    course_title = serializers.CharField(source="course.title", read_only=True)

    class Meta:
        model = CurriculumCourse
        fields = ["id", "curriculum_version", "course", "course_code", "course_title", "category", "is_required"]


class CourseSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True)
    prerequisites = serializers.SerializerMethodField()
    offerings = CourseOfferingSerializer(many=True, read_only=True)

    class Meta:
        model = Course
        fields = [
            "id", "code", "title", "department", "department_name", "description", "units",
            "learning_objectives", "syllabus", "lecture_information", "required_readings",
            "assessment_structure", "lab_requirements", "difficulty", "source_reference",
            "licence", "content_origin", "is_verified", "is_active", "created_at", "updated_at",
            "external_source", "external_id", "external_url", "prerequisite_text", "last_synced_at",
            "units_status", "prerequisites_verified",
            "prerequisites", "offerings",
        ]

    def get_prerequisites(self, obj):
        links = obj.prerequisite_links.select_related("prerequisite").all()
        return [
            {"id": l.id, "kind": l.kind, "code": l.prerequisite.code, "title": l.prerequisite.title, "note": l.note}
            for l in links
        ]


class CourseListSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True)
    prerequisite_codes = serializers.SerializerMethodField()

    class Meta:
        model = Course
        fields = ["id", "code", "title", "department", "department_name", "description", "units", "units_status", "difficulty", "is_verified", "is_active", "content_origin", "external_source", "external_id", "prerequisite_codes", "prerequisites_verified"]

    def get_prerequisite_codes(self, obj):
        return [l.prerequisite.code for l in obj.prerequisite_links.all()]


class CourseVersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = CourseVersion
        fields = ["id", "course", "snapshot", "change_note", "created_at"]
