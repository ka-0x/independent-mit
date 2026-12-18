"""Academic records services: course completion, mastery updates, transcript data, semester reports."""
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from apps.identity.models import record_audit
from .models import AcademicRecord, LearningOutcome, MasteryRecord, SemesterReport


def update_mastery_from_grades(student, course):
    """Infer topic mastery from graded assessment evidence only.

    Lecture completion is never used to infer mastery. Each outcome of the course
    receives the average percentage of the student's graded attempts for that course
    (latest attempt per assessment), with the submissions listed as evidence.
    """
    from apps.assessment.models import Submission

    outcomes = list(LearningOutcome.objects.filter(course=course))
    if not outcomes:
        return
    latest = {}
    subs = Submission.objects.filter(student=student, assessment__course=course, grade__isnull=False).select_related("assessment", "grade")
    for s in subs:
        prev = latest.get(s.assessment_id)
        if prev is None or s.attempt_number >= prev.attempt_number:
            latest[s.assessment_id] = s
    evidence = []
    percentages = []
    for s in latest.values():
        g = s.grade
        percentages.append(float(g.percentage))
        evidence.append({
            "submission_id": s.id, "assessment": s.assessment.title, "kind": s.assessment.kind,
            "percentage": float(g.percentage), "attempt": s.attempt_number, "finalized": g.is_finalized,
            "graded_at": g.graded_at.isoformat(),
        })
    if not percentages:
        return
    avg = sum(percentages) / len(percentages)
    for outcome in outcomes:
        MasteryRecord.objects.update_or_create(
            student=student, outcome=outcome,
            defaults={"score": Decimal(str(round(avg, 2))), "evidence": evidence, "assessments_counted": len(percentages)},
        )


@transaction.atomic
def complete_enrolment(enrolment, actor=None):
    """Mark an enrolment complete and write the authoritative academic record.

    The score comes from finalized grades for that course (weighted by assessment points)
    when available; the student may also record a supplementary self-assessment result.
    """
    from apps.assessment.models import Submission

    course = enrolment.offering.course
    subs = Submission.objects.filter(student=enrolment.student, assessment__course=course, grade__is_finalized=True).select_related("assessment", "grade")
    total_points = sum(float(s.grade.score) for s in subs)
    total_max = sum(float(s.grade.max_points) for s in subs)
    score = round(total_points / total_max * 100, 2) if total_max else None
    record_type = AcademicRecord.Type.COURSE_COMPLETION if subs.exists() else AcademicRecord.Type.SUPPLEMENTARY
    record, created = AcademicRecord.objects.update_or_create(
        student=enrolment.student, course=course, record_type=record_type, term=enrolment.offering.term,
        defaults={
            "enrolment": enrolment, "status": AcademicRecord.Status.COMPLETED, "score": Decimal(str(score)) if score is not None else None,
            "letter_grade": ("A" if score >= 90 else "B" if score >= 80 else "C" if score >= 70 else "D" if score >= 60 else "F") if score is not None else "",
            "units": course.units,
            "source_reference": "Independent MIT assessment record (not an official MIT grade)",
            "note": f"Based on {subs.count()} finalized assessment(s)." if subs.exists() else "Marked complete without finalized assessments (supplementary mastery record).",
        },
    )
    enrolment.status = enrolment.Status.COMPLETED
    enrolment.save(update_fields=["status"])
    record_audit(actor, "record.course_completion", "AcademicRecord", record.pk, {"course": course.code, "score": score})
    return {"id": record.id, "course": course.code, "score": float(record.score) if record.score is not None else None, "letter_grade": record.letter_grade, "units": float(record.units), "record_type": record.record_type}


def build_semester_report(student, term):
    from apps.assessment.models import Submission
    from apps.learning.models import ActivityCompletion, Enrolment, LearningActivity

    enrolments = Enrolment.objects.filter(student=student, offering__term=term).select_related("offering__course")
    courses = []
    for e in enrolments:
        c = e.offering.course
        subs = Submission.objects.filter(student=student, assessment__course=c).select_related("grade", "assessment").order_by("-submitted_at")
        graded = [s for s in subs if hasattr(s, "grade")]
        total = LearningActivity.objects.filter(course=c).count()
        done = ActivityCompletion.objects.filter(user=student, activity__course=c).count()
        courses.append({
            "course": c.code, "title": c.title, "units": float(c.units), "status": e.status,
            "average_percent": round(sum(float(s.grade.percentage) for s in graded) / len(graded), 1) if graded else None,
            "assessments_graded": len(graded),
            "submissions": [{"assessment": s.assessment.title, "attempt": s.attempt_number, "percentage": float(s.grade.percentage) if hasattr(s, "grade") else None, "finalized": s.grade.is_finalized if hasattr(s, "grade") else False} for s in subs[:20]],
            "learning_progress_percent": round(100 * done / total, 1) if total else 0.0,
        })
    units = sum(c["units"] for c in courses)
    averages = [c["average_percent"] for c in courses if c["average_percent"] is not None]
    summary = {"term": term.code, "term_name": term.name, "courses": courses, "total_units": units, "overall_average": round(sum(averages) / len(averages), 1) if averages else None, "generated_at": timezone.now().isoformat(), "note": "Independent academic report. Not an official MIT transcript."}
    report = SemesterReport.objects.create(student=student, term=term, summary=summary, narrative="")
    return report
