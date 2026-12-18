from collections import defaultdict

from django.db.models import Sum
from django.utils import timezone
from rest_framework import serializers, viewsets
from rest_framework.decorators import api_view
from rest_framework.response import Response

from apps.assessment.models import Submission
from apps.learning.models import ActivityCompletion, Enrolment, LearningActivity
from .models import StudySession


class StudySessionSerializer(serializers.ModelSerializer):
    course_code = serializers.CharField(source="course.code", read_only=True, default=None)

    class Meta:
        model = StudySession
        fields = ["id", "course", "course_code", "activity", "started_at", "minutes", "focus", "notes", "created_at"]
        read_only_fields = ["created_at"]

    def validate_minutes(self, value):
        if value < 1 or value > 24 * 60:
            raise serializers.ValidationError("Minutes must be between 1 and 1440.")
        return value


class StudySessionViewSet(viewsets.ModelViewSet):
    serializer_class = StudySessionSerializer

    def get_queryset(self):
        qs = StudySession.objects.filter(student=self.request.user).select_related("course")
        if self.request.query_params.get("course"):
            qs = qs.filter(course_id=self.request.query_params["course"])
        return qs

    def perform_create(self, serializer):
        serializer.save(student=self.request.user)


def build_analytics(user):
    """Course intelligence: performance, mastery, workload and recommendations.

    Mastery is derived from graded assessment evidence (MasteryRecord) — never
    from lecture completion. Completion percentages are reported separately.
    """
    from apps.degree_audit.engine import run_audit
    from apps.records.models import MasteryRecord

    enrolments = list(Enrolment.objects.filter(student=user).exclude(status="dropped").select_related("offering__course", "offering__term"))
    course_ids = list({e.offering.course_id for e in enrolments} | set(Submission.objects.filter(student=user).values_list("assessment__course_id", flat=True)))
    from apps.catalog.models import Course
    courses = {c.id: c for c in Course.objects.filter(id__in=course_ids)}

    per_course = {}
    for cid, course in courses.items():
        subs = list(Submission.objects.filter(student=user, assessment__course_id=cid).select_related("assessment", "grade").order_by("submitted_at"))
        graded = [s for s in subs if hasattr(s, "grade")]
        latest_by_assessment = {}
        for s in graded:
            prev = latest_by_assessment.get(s.assessment_id)
            if prev is None or s.attempt_number >= prev.attempt_number:
                latest_by_assessment[s.assessment_id] = s
        by_kind = defaultdict(list)
        for s in latest_by_assessment.values():
            by_kind[s.assessment.kind].append(float(s.grade.percentage))
        activities = list(LearningActivity.objects.filter(course=course))
        completed_ids = set(ActivityCompletion.objects.filter(user=user, activity__course=course).values_list("activity_id", flat=True))
        study_minutes = StudySession.objects.filter(student=user, course=course).aggregate(m=Sum("minutes"))["m"] or 0
        estimated_remaining = sum(a.estimated_minutes for a in activities if a.id not in completed_ids)
        per_course[course.code] = {
            "course_id": course.id, "code": course.code, "title": course.title, "units": float(course.units),
            "assessment_average": round(sum(float(s.grade.percentage) for s in latest_by_assessment.values()) / len(latest_by_assessment), 1) if latest_by_assessment else None,
            "assessments_graded": len(latest_by_assessment),
            "assessments_finalized": sum(1 for s in latest_by_assessment.values() if s.grade.is_finalized),
            "by_kind": {k: {"average": round(sum(v) / len(v), 1), "count": len(v)} for k, v in by_kind.items()},
            "learning_progress": {"completed": len(completed_ids & {a.id for a in activities}), "total": len(activities), "percent": round(100 * len(completed_ids & {a.id for a in activities}) / len(activities), 1) if activities else 0.0},
            "estimated_remaining_minutes": estimated_remaining,
            "actual_study_minutes": study_minutes,
            "submissions": len(subs),
            "late_submissions": sum(1 for s in subs if s.is_late),
        }

    mastery = list(MasteryRecord.objects.filter(student=user).select_related("outcome__course"))
    weak_topics = [{"course": m.outcome.course.code, "outcome": m.outcome.code, "description": m.outcome.description, "score": float(m.score), "assessments_counted": m.assessments_counted} for m in mastery if float(m.score) < 70]
    strong_topics = [{"course": m.outcome.course.code, "outcome": m.outcome.code, "description": m.outcome.description, "score": float(m.score)} for m in mastery if float(m.score) >= 85]
    mastery_out = [{"course": m.outcome.course.code, "outcome": m.outcome.code, "description": m.outcome.description, "score": float(m.score), "assessments_counted": m.assessments_counted, "evidence": m.evidence} for m in mastery]

    # Exam performance
    exam_rows = []
    for s in Submission.objects.filter(student=user, assessment__kind__in=["midterm", "final", "quiz", "practical"], grade__isnull=False).select_related("assessment__course", "grade").order_by("-submitted_at"):
        exam_rows.append({"course": s.assessment.course.code, "exam": s.assessment.title, "kind": s.assessment.kind, "percentage": float(s.grade.percentage), "letter": s.grade.letter, "attempt": s.attempt_number, "submitted_at": s.submitted_at, "finalized": s.grade.is_finalized})

    # Semester comparison
    terms = defaultdict(lambda: {"courses": set(), "percentages": [], "study_minutes": 0})
    for e in enrolments:
        terms[e.offering.term.code]["courses"].add(e.offering.course.code)
    for s in Submission.objects.filter(student=user, grade__isnull=False).select_related("grade"):
        terms["All time"]["percentages"].append(float(s.grade.percentage))
    for ss in StudySession.objects.filter(student=user).select_related("course"):
        terms[ss.started_at.strftime("%Y-%m")]["study_minutes"] += ss.minutes
    semester_rows = [{"period": k, "courses": sorted(v["courses"]), "average": round(sum(v["percentages"]) / len(v["percentages"]), 1) if v["percentages"] else None, "graded_count": len(v["percentages"]), "study_minutes": v["study_minutes"]} for k, v in terms.items() if v["courses"] or v["percentages"] or v["study_minutes"]]

    # Recommendations (rule-based, explainable)
    recommendations = []
    for w in weak_topics:
        recommendations.append({"priority": "high", "type": "revision", "title": f"Revise {w['description']}", "detail": f"Your mastery evidence in {w['course']} ({w['outcome']}) averages {w['score']:.0f}% across {w['assessments_counted']} graded assessment(s). Review the related lectures, then attempt the practice exercises and a resubmission.", "course": w["course"]})
    for c in per_course.values():
        if c["assessment_average"] is not None and c["assessment_average"] < 70:
            recommendations.append({"priority": "high", "type": "performance", "title": f"Seek help in {c['code']}", "detail": f"Your assessment average in {c['code']} is {c['assessment_average']}%. Book office hours or ask the Teaching Assistant Agent about the weakest topics.", "course": c["code"]})
        if c["late_submissions"]:
            recommendations.append({"priority": "medium", "type": "workload", "title": f"Plan deadlines for {c['code']}", "detail": f"You have {c['late_submissions']} late submission(s) in {c['code']}. Break the next assignment into smaller steps in the Class Planner.", "course": c["code"]})
        if c["estimated_remaining_minutes"] > c["actual_study_minutes"] and c["estimated_remaining_minutes"] > 0:
            recommendations.append({"priority": "low", "type": "workload", "title": f"Schedule study time for {c['code']}", "detail": f"About {c['estimated_remaining_minutes']} minutes of estimated learning activities remain, and you have recorded {c['actual_study_minutes']} minutes of study for this course.", "course": c["code"]})
        if c["learning_progress"]["percent"] >= 90 and c["assessments_graded"] == 0:
            recommendations.append({"priority": "low", "type": "mastery", "title": f"Evidence of mastery needed for {c['code']}", "detail": f"You completed {c['learning_progress']['percent']}% of learning activities, but there are no graded assessments yet. Lecture completion alone does not show mastery — submit an assessment.", "course": c["code"]})
    if not recommendations:
        recommendations.append({"priority": "low", "type": "general", "title": "Keep collecting evidence", "detail": "No weak topics detected yet. Submit assessments so that mastery can be measured from graded evidence.", "course": None})

    audit = run_audit(user)
    study_total = StudySession.objects.filter(student=user).aggregate(m=Sum("minutes"))["m"] or 0
    return {
        "generated_at": timezone.now().isoformat(),
        "courses": list(per_course.values()),
        "mastery": mastery_out,
        "weak_topics": weak_topics,
        "strong_topics": strong_topics,
        "exams": exam_rows,
        "semesters": semester_rows,
        "recommendations": recommendations,
        "study": {"total_minutes": study_total, "by_focus": list(StudySession.objects.filter(student=user).values("focus").annotate(minutes=Sum("minutes")).order_by("-minutes"))},
        "degree_progress": {"progress_percent": audit["summary"].get("progress_percent"), "completed_units": audit["summary"].get("completed_units"), "remaining_units": audit["summary"].get("remaining_units"), "prerequisite_violations": len(audit.get("violations", []))},
        "note": "Mastery scores come only from graded assessment evidence. Learning progress (completed activities) is shown separately and is never treated as mastery.",
    }


@api_view(["GET"])
def analytics(request):
    return Response(build_analytics(request.user))
