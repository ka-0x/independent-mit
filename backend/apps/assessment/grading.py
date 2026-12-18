"""Assessment grading engine.

Modes:
  auto   — deterministic, rubric-driven. Programming work is executed in the
           sandbox against the assessment's test cases; code-quality and
           efficiency criteria use measurable heuristics. Written/proof work
           cannot be judged meaningfully without a model, so auto mode refuses
           and asks for AI or manual grading.
  ai     — the Assessment Grader Agent applies the rubric using the configured
           model provider. Grades are marked AI-assisted and are never final
           until a human/administrator finalizes them.
  manual — a grader enters points per rubric criterion.
  revision — a grader revises a finalized grade through a grade review.
           The previous grade is preserved in GradeRevision.
"""
import json
import re

from django.db import transaction
from django.utils import timezone
from decimal import Decimal, ROUND_HALF_UP

from apps.identity.models import notify, record_audit
from apps.laboratories.services import SandboxError, run_code, run_tests
from integrations.ai_providers.client import AIUnavailable, chat, provider_status
from .models import (
    AutomatedTestResult, Feedback, Grade, GradeComponent, GradeRevision, GradeReview, Submission,
)


class GradingError(Exception):
    pass


def letter_grade(percentage):
    p = float(percentage)
    if p >= 90:
        return "A"
    if p >= 80:
        return "B"
    if p >= 70:
        return "C"
    if p >= 60:
        return "D"
    return "F"


def _dec(v):
    return Decimal(str(v)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _criteria(submission):
    rubric = submission.assessment.rubric
    if rubric:
        criteria = list(rubric.criteria.all())
        if criteria:
            return criteria
    # Default criteria by assessment kind — never one identical rubric for every discipline.
    from .models import Assessment
    kind = submission.assessment.kind
    if kind == Assessment.Kind.PROGRAMMING:
        specs = [("Tests passed", "correctness", 70, 70), ("Edge cases", "edge_cases", 15, 15), ("Code quality", "code_quality", 15, 15)]
    elif kind in ("proof", "written", "problem_set", "lab_report"):
        specs = [("Correctness of result", "correctness", 40, 40), ("Reasoning and justification", "reasoning", 30, 30), ("Methodology", "methodology", 15, 15), ("Completeness", "completeness", 15, 15)]
    else:
        specs = [("Correctness", "correctness", 50, 50), ("Reasoning", "reasoning", 25, 25), ("Completeness", "completeness", 25, 25)]
    return [_SimpleCriterion(name, kind_, pts, weight) for name, kind_, pts, weight in specs]


class _SimpleCriterion:
    def __init__(self, name, kind, max_points, weight):
        self.id = None
        self.name = name
        self.kind = kind
        self.max_points = Decimal(max_points)
        self.weight = Decimal(weight)
        self.description = ""


def _run_submission_tests(submission, criteria):
    a = submission.assessment
    if not a.test_cases:
        return None
    language = submission.language or a.language or "python"
    try:
        results, meta = run_tests(submission.code, language, a.test_cases, time_limit=5, memory_mb=256)
    except SandboxError:
        # Code execution is disabled on this server (production setting):
        # fall back to heuristic/AI/manual grading with no test results.
        return None
    AutomatedTestResult.objects.filter(submission=submission).delete()
    for i, r in enumerate(results):
        AutomatedTestResult.objects.create(
            submission=submission, test_name=r["name"], passed=r["passed"], output=r.get("output", "")[:8000],
            expected=r.get("expected", "")[:400], runtime_ms=r.get("runtime_ms", 0), hidden=r.get("hidden", False), order=i,
        )
    return results


def _heuristic_code_quality(code):
    """Measured, explainable checks. Returns (ratio, notes)."""
    lines = [l for l in (code or "").splitlines() if l.strip()]
    notes = []
    score = 0.0
    if lines:
        score += 0.25
        notes.append("Source file is not empty.")
    if re.search(r"^\s*(def |class |int main\s*\()", code or "", re.M):
        score += 0.25
        notes.append("Code is organised into named functions or classes.")
    if re.search(r"(\"\"\"|'''|^\s*//|^\s*/\*|^\s*#)", code or "", re.M):
        score += 0.25
        notes.append("Code includes comments or documentation.")
    long_lines = sum(1 for l in lines if len(l) > 120)
    if lines and long_lines <= max(1, len(lines) // 10):
        score += 0.25
        notes.append("Line lengths are reasonable.")
    else:
        notes.append(f"{long_lines} lines are longer than 120 characters.")
    return min(1.0, score), notes


def _auto_components(submission, criteria, test_results):
    a = submission.assessment
    components = []
    if test_results is not None:
        passed_visible = [r for r in test_results if not r.get("hidden")]
        passed_hidden = [r for r in test_results if r.get("hidden")]
        compile_failed = any(r.get("error") == "Compilation failed." for r in test_results)
        total = len(test_results) or 1
        passed = sum(1 for r in test_results if r["passed"])
        for c in criteria:
            maxp = Decimal(c.max_points)
            comment = ""
            if c.kind == "correctness":
                ratio = 0 if compile_failed else passed / total
                pts = maxp * Decimal(str(ratio))
                comment = f"{passed} of {total} automated tests passed." + (" Compilation failed." if compile_failed else "")
            elif c.kind == "edge_cases":
                pool = passed_hidden if passed_hidden else passed_visible
                denom = len(pool) or 1
                ratio = sum(1 for r in pool if r["passed"]) / denom if pool else 0
                pts = maxp * Decimal(str(ratio))
                comment = f"{sum(1 for r in pool if r['passed'])} of {denom} edge-case tests passed."
            elif c.kind == "efficiency":
                ratio = 1.0 if (passed == total and not any(r.get("timed_out") for r in test_results)) else (0.5 if passed > 0 else 0)
                pts = maxp * Decimal(str(ratio))
                comment = "All tests finished within the time limit." if ratio == 1.0 else "Some tests failed or timed out."
            elif c.kind == "code_quality":
                if compile_failed or passed == 0:
                    pts = Decimal("0")
                    comment = "Code-quality points are not awarded when the program fails to compile or passes no tests."
                else:
                    ratio, notes = _heuristic_code_quality(submission.code)
                    pts = maxp * Decimal(str(ratio))
                    comment = " ".join(notes)
            else:
                return None  # criterion needs AI or manual judgement
            components.append((c, _dec(pts), _dec(maxp), comment))
        return components
    return None


def _ai_grade(submission, criteria):
    """Rubric grading via the configured model. Returns list of (criterion, points, max, comment, feedback_text)."""
    a = submission.assessment
    rubric_lines = "\n".join(
        f"- id={c.id} | {c.name} [{c.kind}] | max {c.max_points} points | {c.description}" for c in criteria
    )
    work = submission.code or submission.text_answer or ""
    files_note = ", ".join(f.filename for f in submission.files.all())
    prompt = f"""You are the Assessment Grader Agent for Independent MIT.
Course: {a.course.code} {a.course.title}
Assessment: {a.title} ({a.kind})
Instructions: {a.instructions[:3000]}
Rubric criteria:
{rubric_lines}

Student submission (attempt {submission.attempt_number}{'; attached files: ' + files_note if files_note else ''}):
---
{work[:12000]}
---
Grade ONLY against the rubric. Award partial credit and explain it. Return strict JSON:
{{"components": [{{"criterion_id": <id or null>, "name": "...", "points": <number>, "max_points": <number>, "comment": "..."}}], "overall_feedback": "...", "missing_work": "..."}}
If the submission is empty or the work cannot be evaluated from the provided text (for example only a scanned PDF was attached), set every points value to 0 and explain why in overall_feedback."""
    result = chat([
        {"role": "system", "content": "You grade strictly and fairly against the given rubric. Output JSON only."},
        {"role": "user", "content": prompt},
    ], temperature=0.1, max_tokens=1500)
    text = result["text"]
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        raise GradingError("The AI grader did not return valid JSON.")
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError as exc:
        raise GradingError(f"The AI grader returned invalid JSON: {exc}")
    by_id = {c.id: c for c in criteria}
    by_name = {c.name.lower(): c for c in criteria}
    comps = []
    for item in data.get("components", []):
        c = by_id.get(item.get("criterion_id")) or by_name.get(str(item.get("name", "")).lower())
        if c is None:
            continue
        maxp = Decimal(c.max_points)
        pts = max(Decimal("0"), min(maxp, Decimal(str(item.get("points", 0)))))
        comps.append((c, _dec(pts), _dec(maxp), str(item.get("comment", ""))[:2000]))
    if not comps:
        raise GradingError("The AI grader returned no rubric components.")
    return comps, data.get("overall_feedback", ""), result["model"]


def _upsert_grade(submission, components, *, mode, agent_name, feedback_text, grader_name="", is_ai=None, reason=""):
    """Write or revise the grade. Finalized grades are never silently overwritten."""
    existing = getattr(submission, "grade", None)
    if existing and existing.is_finalized and mode not in ("revision", "revision_manual"):
        raise GradingError("This grade is finalized. Open a grade review and resolve it to revise the grade.")

    total = sum((c[1] for c in components), Decimal("0"))
    max_points = Decimal(submission.assessment.max_points)
    if submission.is_late and submission.assessment.late_penalty_percent:
        total = total * (Decimal("100") - Decimal(submission.assessment.late_penalty_percent)) / Decimal("100")
        total = _dec(total)
    percentage = _dec(total / max_points * Decimal("100")) if max_points else Decimal("0")
    snapshot_prev = None
    if existing:
        snapshot_prev = {
            "score": float(existing.score), "max_points": float(existing.max_points), "percentage": float(existing.percentage),
            "letter": existing.letter, "is_finalized": existing.is_finalized, "grading_mode": existing.grading_mode,
            "components": [{"name": c.name, "points": float(c.points), "max_points": float(c.max_points), "comment": c.comment} for c in existing.components.all()],
            "feedback": [f.body for f in existing.feedback.all()],
        }
    ai_flag = mode in ("auto", "ai") if is_ai is None else is_ai
    with transaction.atomic():
        if existing:
            grade = existing
            grade.components.all().delete()
            grade.feedback.all().delete()
            grade.revision_count += 1
        else:
            grade = Grade(submission=submission)
        grade.score = total
        grade.max_points = max_points
        grade.percentage = percentage
        grade.letter = letter_grade(percentage)
        grade.is_ai_assisted = ai_flag
        grade.ai_agent_name = agent_name if ai_flag else ""
        grade.grading_mode = mode
        grade.graded_by_name = grader_name or agent_name
        grade.graded_at = timezone.now()
        grade.grading_mode = "manual" if mode == "revision_manual" else mode
        grade.is_finalized = mode in ("manual", "revision_manual")  # manual grades finalize immediately; AI-assisted grades await review
        grade.finalized_at = timezone.now() if grade.is_finalized else None
        grade.save()
        for i, (criterion, pts, maxp, comment) in enumerate(components):
            GradeComponent.objects.create(
                grade=grade, criterion=criterion if getattr(criterion, "id", None) else None,
                name=criterion.name, kind=criterion.kind, points=pts, max_points=maxp, comment=comment, order=i,
            )
        Feedback.objects.create(grade=grade, body=feedback_text or "See component comments.", author_name=grader_name or agent_name, is_ai_generated=ai_flag)
        submission.status = Submission.Status.FINALIZED if grade.is_finalized else Submission.Status.GRADED
        submission.save(update_fields=["status"])
        new_snapshot = {
            "score": float(total), "max_points": float(max_points), "percentage": float(percentage), "letter": grade.letter,
            "is_finalized": grade.is_finalized, "grading_mode": mode,
        }
        if snapshot_prev is not None:
            GradeRevision.objects.create(submission=submission, previous=snapshot_prev, new=new_snapshot, reason=reason or "Grade revised", changed_by_name=grader_name or agent_name)
        record_audit(None, "grade.record" if snapshot_prev is None else "grade.revise", "Submission", submission.pk, {"mode": mode, "percentage": float(percentage), "reason": reason})
        from apps.records.services import update_mastery_from_grades
        update_mastery_from_grades(submission.student, submission.assessment.course)
    return grade


def grade_submission(submission, mode="auto", *, manual_scores=None, feedback_text="", grader_name="", actor=None, reason=""):
    a = submission.assessment
    criteria = _criteria(submission)
    if mode == "manual":
        if not manual_scores:
            raise GradingError("Manual grading needs rubric points (manual_scores).")
        by_key = {}
        for c in criteria:
            if c.id:
                by_key[str(c.id)] = c
            by_key[c.name.lower()] = c
        components = []
        for item in manual_scores:
            c = by_key.get(str(item.get("criterion_id") or "")) or by_key.get(str(item.get("name", "")).lower())
            if c is None:
                continue
            maxp = Decimal(c.max_points)
            pts = max(Decimal("0"), min(maxp, Decimal(str(item.get("points", 0)))))
            components.append((c, _dec(pts), _dec(maxp), str(item.get("comment", ""))[:2000]))
        if not components:
            raise GradingError("None of the supplied scores matched a rubric criterion.")
        existing_grade = getattr(submission, "grade", None)
        manual_mode = "revision_manual" if existing_grade and existing_grade.is_finalized else "manual"
        return _upsert_grade(submission, components, mode=manual_mode, agent_name="Manual grader", grader_name=grader_name or (actor.display_name if actor else "Grader"),
                             feedback_text=feedback_text, is_ai=False, reason=reason)

    if mode == "ai":
        comps, fb, model = _ai_grade(submission, criteria)
        return _upsert_grade(submission, comps, mode="ai", agent_name=f"Assessment Grader Agent ({model})", feedback_text=fb or feedback_text,
                             grader_name=grader_name, is_ai=True, reason=reason or "AI-assisted grading")

    if mode in ("auto", "revision"):
        tests = _run_submission_tests(submission, criteria)
        components = _auto_components(submission, criteria, tests) if tests is not None else None
        if components is None:
            if mode == "auto":
                if provider_status()["configured"]:
                    comps, fb, model = _ai_grade(submission, criteria)
                    return _upsert_grade(submission, comps, mode="ai", agent_name=f"Assessment Grader Agent ({model})", feedback_text=fb, is_ai=True)
                raise GradingError(
                    "Automatic grading needs either automated test cases (for programming work) or a configured AI provider "
                    "(for written, proof, and report work). Configure a provider in .env, or grade manually with a rubric."
                )
            raise GradingError("Cannot auto-revise: this assessment has no automated tests.")
        fb_parts = [f"Automated grading report — {sum(1 for r in tests if r['passed'])}/{len(tests)} tests passed." if tests else "Automated grading report."]
        fb_parts += [f"{c.name}: {pts:g}/{maxp:g} — {comment}" for c, pts, maxp, comment in components]
        fb_parts.append("This grade was produced by automated assessment (AI-assisted). You can request a review if you believe it is wrong.")
        rev_count = GradeRevision.objects.filter(submission=submission).count()
        return _upsert_grade(submission, components, mode="auto", agent_name="Assessment Grader Agent (automated tests + rubric heuristics)",
                             feedback_text="\n".join(fb_parts), is_ai=True, reason=reason or ("Grade review accepted" if rev_count else ""))
    raise GradingError(f"Unknown grading mode: {mode}")


def finalize_grade(submission, actor=None):
    grade = getattr(submission, "grade", None)
    if not grade:
        raise GradingError("No grade exists yet.")
    if grade.is_finalized:
        return grade
    grade.is_finalized = True
    grade.finalized_at = timezone.now()
    grade.save(update_fields=["is_finalized", "finalized_at"])
    submission.status = Submission.Status.FINALIZED
    submission.save(update_fields=["status"])
    record_audit(actor, "grade.finalize", "Submission", submission.pk, {"percentage": float(grade.percentage)})
    notify(submission.student, f"Grade finalized: {submission.assessment.course.code} — {submission.assessment.title}", f"Result: {float(grade.percentage):.1f}% ({grade.letter}). This is an independent assessment, not an official MIT grade.", "assessment", "/grades")
    return grade
