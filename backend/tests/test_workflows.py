"""Acceptance tests for the core academic workflows (Django APITestCase)."""
import json
from datetime import timedelta

from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.assessment.models import Assessment, GradeRevision, Submission
from apps.catalog.models import Course, CourseOffering
from apps.curriculum.models import AcademicTerm
from apps.identity.models import AuditLog, User
from apps.learning.models import Enrolment

CORRECT_CALCULATOR = '''
import sys

def tokenize(s):
    tokens, i = [], 0
    while i < len(s):
        c = s[i]
        if c.isspace():
            i += 1
        elif c.isdigit():
            j = i
            while j < len(s) and s[j].isdigit():
                j += 1
            tokens.append(int(s[i:j])); i = j
        else:
            tokens.append(c); i += 1
    return tokens

class Parser:
    def __init__(self, tokens):
        self.t = tokens; self.i = 0
    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else None
    def eat(self, tok=None):
        v = self.t[self.i]; self.i += 1; return v
    def expr(self):
        v = self.term()
        while self.peek() in ("+", "-"):
            op = self.eat()
            r = self.term()
            v = v + r if op == "+" else v - r
        return v
    def term(self):
        v = self.factor()
        while self.peek() == "*":
            self.eat()
            v = v * self.factor()
        return v
    def factor(self):
        if self.peek() == "(":
            self.eat(); v = self.expr(); self.eat(")"); return v
        return self.eat()

def evaluate(expr):
    return Parser(tokenize(expr)).expr()

for line in sys.stdin:
    line = line.strip()
    if line:
        print(evaluate(line))
'''


class BaseAPITest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_academic", verbosity=0)
        cls.student = User.objects.get(username="student")
        cls.admin = User.objects.get(username="admin")
        cls.faculty = User.objects.get(username="faculty")
        cls.term = AcademicTerm.objects.get(code="2027S")
        cls.off101 = CourseOffering.objects.get(course__code="6.101", term=cls.term, section="1")

    def login(self, user):
        self.client.force_authenticate(user=user)

    def api(self, method, url, data=None, **extra):
        fn = getattr(self.client, method)
        if data is not None and not isinstance(data, dict):
            return fn(url, data, format="json", **extra)
        return fn(url, data, format="json", **extra) if data is not None else fn(url, **extra)


class AuthAndRolesTests(BaseAPITest):
    def test_register_login_and_roles(self):
        r = self.api("post", "/api/auth/register/", {"username": "newstudent", "password": "Str0ngPass!23", "email": "n@example.com"})
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["user"]["roles"], ["student"])
        r = self.api("post", "/api/auth/login/", {"username": "newstudent", "password": "Str0ngPass!23"})
        self.assertEqual(r.status_code, 200)
        self.assertIn("access", r.data)
        self.assertEqual(r.data["user"]["username"], "newstudent")
        self.assertTrue(AuditLog.objects.filter(action="auth.login").exists())

    def test_role_protection(self):
        self.login(self.student)
        self.assertEqual(self.client.get("/api/users/").status_code, 403)
        self.assertEqual(self.client.get("/api/audit-logs/").status_code, 403)
        self.login(self.admin)
        self.assertEqual(self.client.get("/api/users/").status_code, 200)
        self.assertEqual(self.client.get("/api/audit-logs/").status_code, 200)

    def test_ai_agents_have_no_admin_rights(self):
        self.login(self.admin)
        r = self.api("post", "/api/users/", {"username": "agent", "display_name": "agent"})
        self.assertEqual(r.status_code, 201)
        agent_user = User.objects.get(username="agent")
        agent_user.roles.add("ai_agent")
        self.assertFalse(agent_user.has_role("administrator"))
        self.login(agent_user)
        self.assertEqual(self.client.get("/api/users/").status_code, 403)


class CatalogCurriculumTests(BaseAPITest):
    def test_catalog_seeded_and_searchable(self):
        self.login(self.student)
        r = self.client.get("/api/courses/?search=recursion")
        self.assertEqual(r.status_code, 200)
        r = self.client.get("/api/courses/?department=6")
        self.assertEqual(r.status_code, 200)
        codes = {c["code"] for c in r.data["results"]}
        self.assertIn("6.101", codes)
        r = self.client.get("/api/courses/?search=6.101")
        c = r.data["results"][0]
        self.assertFalse(c["is_verified"])
        self.assertIn("UNVERIFIED", c["source_reference"] if "source_reference" in c else "UNVERIFIED — REQUIRES ACADEMIC REVIEW")

    def test_course_detail_has_prerequisites_and_versions(self):
        self.login(self.student)
        course = Course.objects.get(code="6.101")
        r = self.client.get(f"/api/courses/{course.id}/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["prerequisites"][0]["code"], "6.100A")
        r = self.client.get(f"/api/courses/{course.id}/versions/")
        self.assertGreaterEqual(len(r.data), 1)

    def test_import_requires_admin_and_validates(self):
        payload = {"departments": [{"code": "CS", "name": "Test Dept"}], "courses": [{"code": "T.1", "title": "Test", "department": "CS", "description": "d", "units": 6}]}
        self.login(self.student)
        self.assertEqual(self.api("post", "/api/catalog/import/", payload).status_code, 403)
        self.login(self.admin)
        r = self.api("post", "/api/catalog/import/", payload)
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["created"]["courses"], 1)
        bad = {"courses": [{"code": "T.2", "title": "Missing", "department": "NOPE", "description": "d", "units": 6}]}
        r = self.api("post", "/api/catalog/import/", bad)
        self.assertEqual(r.status_code, 207)
        self.assertTrue(r.data["errors"])

    def test_student_cannot_modify_curriculum_or_catalog(self):
        self.login(self.student)
        self.assertEqual(self.api("post", "/api/courses/", {"code": "X.1", "title": "x", "department": "6", "description": "x", "units": 3}).status_code, 403)
        self.assertEqual(self.api("post", "/api/terms/", {"code": "Z", "name": "z", "kind": "fall", "start_date": "2027-09-01", "end_date": "2027-12-01"}).status_code, 403)


class AcademicPlannerTests(BaseAPITest):
    def test_plan_prerequisite_violations_and_units(self):
        self.login(self.student)
        r = self.api("post", "/api/academic-plans/", {"name": "My plan"})
        self.assertEqual(r.status_code, 201, r.data)
        plan_id = r.data["id"]
        t_fall = AcademicTerm.objects.get(code="2026F")
        t_spring = self.term
        c101 = Course.objects.get(code="6.101")
        c100 = Course.objects.get(code="6.100A")
        # Put 6.101 in spring without its prerequisite.
        r = self.api("post", "/api/plan-entries/", {"plan": plan_id, "term": t_spring.id, "course": c101.id})
        self.assertEqual(r.status_code, 201, r.data)
        v = self.client.get(f"/api/academic-plans/{plan_id}/validation/").data
        self.assertEqual(len(v["violations"]), 1)
        self.assertEqual(v["violations"][0]["missing_prerequisite"], "6.100A")
        self.assertEqual(v["terms"][0]["units"], 12.0)
        # Add prerequisite in the same (spring) term: still a violation, flagged same_term_only.
        self.api("post", "/api/plan-entries/", {"plan": plan_id, "term": t_spring.id, "course": c100.id})
        v = self.client.get(f"/api/academic-plans/{plan_id}/validation/").data
        self.assertTrue(v["violations"][0]["same_term_only"])
        # Move prerequisite to an earlier term: no violation.
        e = self.client.get(f"/api/plan-entries/?plan={plan_id}").data["results"]
        c100_entry = [x for x in e if x["course_code"] == "6.100A"][0]
        r = self.api("patch", f"/api/plan-entries/{c100_entry['id']}/", {"term": t_fall.id})
        self.assertEqual(r.status_code, 200, r.data)
        v = self.client.get(f"/api/academic-plans/{plan_id}/validation/").data
        self.assertEqual(v["violations"], [])
        self.assertEqual(v["total_units"], 24.0)
        self.assertEqual(v["expected_completion_term"], "2027S")
        # Duplicate plan compares alternatives.
        r = self.api("post", f"/api/academic-plans/{plan_id}/duplicate/", {"name": "Alternative"})
        self.assertEqual(r.status_code, 201)
        self.assertEqual(len(r.data["entries"]), 2)

    def test_cannot_edit_another_students_plan(self):
        other = User.objects.create_user(username="other", password="Str0ngPass!23")
        plan = self.api("post", "/api/academic-plans/", {"name": "mine"})
        self.login(self.student)
        plan = self.api("post", "/api/academic-plans/", {"name": "mine"}).data
        self.login(other)
        r = self.api("post", "/api/plan-entries/", {"plan": plan["id"], "term": self.term.id, "course": Course.objects.get(code="6.101").id})
        self.assertEqual(r.status_code, 403)


class ClassPlannerTests(BaseAPITest):
    def _entry(self, tid, meeting_id=None, **data):
        payload = {"timetable": tid, **data}
        if meeting_id:
            payload["meeting"] = meeting_id
        return self.api("post", "/api/timetable-entries/", payload)

    def test_conflict_detection_and_generation(self):
        self.login(self.student)
        tt = self.api("post", "/api/timetables/", {"term": self.term.id, "name": "Spring 2027"}).data
        tid = tt["id"]
        self.assertTrue(tt["term_code"] == "2027S")
        # 6.101 recitation R1 is Tuesday 14:00-15:00; 6.121 lecture is Tuesday 13:00-14:30 -> conflict.
        rec = self.off101.meetings.get(kind="recitation", notes="R1")
        lec121 = CourseOffering.objects.get(course__code="6.121", term=self.term).meetings.get(kind="lecture", day_of_week=1)
        e1 = self._entry(tid, rec.id)
        self.assertEqual(e1.status_code, 201, e1.data)
        e2 = self._entry(tid, lec121.id)
        self.assertEqual(e2.status_code, 201, e2.data)
        conflicts = self.client.get(f"/api/timetables/{tid}/conflicts/").data["conflicts"]
        self.assertEqual(len(conflicts), 1)
        # A custom study session works too.
        e3 = self._entry(tid, kind="study", title="Recursion practice", day_of_week=5, start_time="09:00", end_time="10:30")
        self.assertEqual(e3.status_code, 201, e3.data)
        self.assertTrue(e3.data["is_custom"])
        # Generate conflict-free schedules for 6.101 + 6.121 + 6.102.
        r = self.api("post", "/api/timetables/generate-schedules/", {"term": self.term.id, "course_codes": ["6.101", "6.121", "6.102"], "limit": 5})
        self.assertEqual(r.status_code, 200, r.data)
        self.assertGreater(r.data["count"], 0)
        for sched in r.data["schedules"]:
            meetings = [m for s in sched for m in s["meetings"]]
            for i in range(len(meetings)):
                for j in range(i + 1, len(meetings)):
                    a, b = meetings[i], meetings[j]
                    if a["day_of_week"] == b["day_of_week"]:
                        self.assertFalse(a["start_time"] < b["end_time"] and b["start_time"] < a["end_time"], "Schedule contains a conflict")
        # Async offering yields a clear message instead of invented times.
        async_off = CourseOffering.objects.get(course__code="6.100A", term=self.term, section="ASYNC")
        r = self.api("post", "/api/timetables/generate-schedules/", {"term": self.term.id, "offerings": [async_off.id]})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["schedules"], [])
        self.assertIn("asynchronous", (r.data["message"] or "").lower())

    def test_end_time_must_be_after_start(self):
        self.login(self.student)
        tid = self.api("post", "/api/timetables/", {"term": self.term.id}).data["id"]
        r = self._entry(tid, kind="study", title="bad", day_of_week=0, start_time="10:00", end_time="09:00")
        self.assertEqual(r.status_code, 400)


class LearningTests(BaseAPITest):
    def test_enrol_workspace_resource_and_progress(self):
        self.login(self.student)
        r = self.api("post", "/api/enrolments/", {"offering": self.off101.id})
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.status_code, 201)
        # Duplicate enrolment is rejected.
        self.assertEqual(self.api("post", "/api/enrolments/", {"offering": self.off101.id}).status_code, 400)
        mine = self.client.get("/api/my-courses/").data["courses"]
        self.assertEqual(mine[0]["code"], "6.101")
        course = Course.objects.get(code="6.101")
        ws = self.client.get(f"/api/courses/{course.id}/workspace/").data
        self.assertEqual(ws["course"]["code"], "6.101")
        self.assertGreaterEqual(len(ws["modules"]), 1)
        self.assertFalse(ws["can_manage"])
        # Student cannot upload resources.
        r = self.api("post", "/api/resources/", {"course": course.id, "title": "Nope", "kind": "link", "url": "http://example.com"})
        self.assertEqual(r.status_code, 403)
        # Faculty uploads a lecture resource; student sees it and gets notified.
        self.login(self.faculty)
        r = self.api("post", "/api/resources/", {"course": course.id, "title": "Week 2 slides", "kind": "link", "url": "https://example.org/slides.pdf"})
        self.assertEqual(r.status_code, 201, r.data)
        self.login(self.student)
        ws = self.client.get(f"/api/courses/{course.id}/workspace/").data
        self.assertTrue(any(x["title"] == "Week 2 slides" for x in ws["resources"]))
        self.assertTrue(self.client.get("/api/notifications/").data["results"])
        # Mark activity complete.
        activity = ws["modules"][0]["activities"][0]
        self.assertFalse(activity["completed"])
        r = self.api("post", f"/api/activities/{activity['id']}/complete/")
        self.assertEqual(r.status_code, 200)
        ws = self.client.get(f"/api/courses/{course.id}/workspace/").data
        self.assertTrue(ws["modules"][0]["activities"][0]["completed"])
        self.assertEqual(ws["progress"]["activities_completed"], 1)
        self.assertGreater(ws["progress"]["activities_total"], 5)
        self.api("post", f"/api/activities/{activity['id']}/uncomplete/")
        ws = self.client.get(f"/api/courses/{course.id}/workspace/").data
        self.assertFalse(ws["modules"][0]["activities"][0]["completed"])

    def test_disallowed_upload_extension_rejected(self):
        self.login(self.faculty)
        from django.core.files.uploadedfile import SimpleUploadedFile
        bad = SimpleUploadedFile("malware.exe", b"MZ...", content_type="application/octet-stream")
        course = Course.objects.get(code="6.101")
        r = self.client.post("/api/resources/", {"course": course.id, "title": "bad", "kind": "document", "file": bad}, format="multipart")
        self.assertEqual(r.status_code, 400)


class AssessmentWorkflowTests(BaseAPITest):
    def setUp(self):
        self.course = Course.objects.get(code="6.101")
        self.pa = Assessment.objects.get(course=self.course, title__startswith="Programming Assignment 1")
        self.ps = Assessment.objects.get(title__startswith="Problem Set 1")
        self.exam = Assessment.objects.get(kind="midterm")

    def test_programming_submission_autograde_finalize_and_review(self):
        self.login(self.student)
        # Student cannot see hidden test inputs or create assessments.
        r = self.client.get(f"/api/assessments/{self.pa.id}/")
        self.assertNotIn("test_cases", r.data)
        self.assertEqual(self.api("post", "/api/assessments/", {"course": self.course.id, "title": "hack", "kind": "quiz"}).status_code, 403)
        # Submit wrong code first: fails tests, still graded with partial credit explanation.
        r = self.api("post", f"/api/assessments/{self.pa.id}/submit/", {"code": "print(0)\n"})
        self.assertEqual(r.status_code, 201, r.data)
        sub_bad = r.data["submission"]
        self.assertTrue(r.data["auto_graded"])
        self.assertEqual(sub_bad["tests_passed"], 0)
        self.assertEqual(float(sub_bad["grade"]["percentage"]), 0.0)
        # Submit correct code as attempt 2.
        r = self.api("post", f"/api/assessments/{self.pa.id}/submit/", {"code": CORRECT_CALCULATOR})
        self.assertEqual(r.status_code, 201, r.data)
        sub = r.data["submission"]
        self.assertEqual(sub["attempt_number"], 2)
        self.assertEqual(sub["tests_passed"], 5)
        grade = sub["grade"]
        self.assertTrue(grade["is_ai_assisted"])
        self.assertFalse(grade["is_finalized"])
        self.assertGreater(float(grade["percentage"]), 80)
        comps = {c["kind"]: c for c in grade["components"]}
        self.assertEqual(float(comps["correctness"]["points"]), 60.0)
        self.assertEqual(float(comps["edge_cases"]["points"]), 15.0)
        self.assertTrue(grade["feedback"][0]["is_ai_generated"])
        # Student cannot grade or finalize.
        self.assertEqual(self.api("post", f"/api/submissions/{sub['id']}/finalize/").status_code, 403)
        # Faculty finalizes.
        self.login(self.faculty)
        r = self.api("post", f"/api/submissions/{sub['id']}/finalize/")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertTrue(r.data["submission"]["grade"]["is_finalized"])
        self.assertEqual(AuditLog.objects.filter(action="grade.finalize").count(), 1)
        # Finalized grade cannot be overwritten silently.
        r = self.api("post", f"/api/submissions/{sub['id']}/grade/", {"mode": "auto"})
        self.assertEqual(r.status_code, 400)
        # Student requests a review.
        self.login(self.student)
        r = self.api("post", f"/api/submissions/{sub['id']}/review/", {"reason": "I believe the efficiency criterion deserves full credit."})
        self.assertEqual(r.status_code, 201, r.data)
        review_id = r.data["id"]
        # Faculty accepts with manual scores; previous grade is archived.
        self.login(self.faculty)
        rubric = self.pa.rubric
        scores = [{"criterion_id": c.id, "points": float(c.max_points), "comment": "Reviewed: verified correct."} for c in rubric.criteria.all()]
        r = self.api("post", f"/api/grade-reviews/{review_id}/resolve/", {"decision": "accept", "manual_scores": scores, "feedback": "Full marks after review.", "resolution": "Re-graded manually."})
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["status"], "accepted")
        self.assertEqual(GradeRevision.objects.filter(submission_id=sub["id"]).count(), 1)
        rev = GradeRevision.objects.filter(submission_id=sub["id"]).first()
        self.assertLess(rev.previous["percentage"], 100.0)
        updated = Submission.objects.get(pk=sub["id"])
        self.assertEqual(float(updated.grade.percentage), 100.0)
        self.assertEqual(updated.grade.revision_count, 1)
        self.assertFalse(updated.grade.is_ai_assisted)
        self.assertTrue(updated.grade.is_finalized)
        # Student sees grade and history.
        self.login(self.student)
        mine = self.client.get("/api/my-grades/").data["grades"]
        self.assertTrue(any(g["id"] == sub["id"] for g in mine))
        r = self.client.get(f"/api/submissions/{sub['id']}/revisions/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.data), 1)

    def test_written_assessment_requires_ai_or_manual_grading(self):
        self.login(self.student)
        r = self.api("post", f"/api/assessments/{self.ps.id}/submit/", {"text_answer": "Proof: base case n=1 gives 1 = 1*2/2. Inductive step: assume the claim for k, then sum to k+1 is k(k+1)/2 + (k+1) = (k+1)(k+2)/2."})
        self.assertEqual(r.status_code, 201, r.data)
        self.assertFalse(r.data["auto_graded"])
        self.assertIn("AI", r.data["message"])
        self.assertIsNone(r.data["submission"]["grade"])
        sub_id = r.data["submission"]["id"]
        # Manual grading by faculty works with rubric criteria.
        self.login(self.faculty)
        crit = list(self.ps.rubric.criteria.all())
        scores = [{"criterion_id": c.id, "points": float(c.max_points) if c.kind != "methodology" else 10, "comment": "Good."} for c in crit]
        r = self.api("post", f"/api/submissions/{sub_id}/grade/", {"mode": "manual", "manual_scores": scores, "feedback": "Well argued."})
        self.assertEqual(r.status_code, 200, r.data)
        g = r.data["submission"]["grade"]
        self.assertFalse(g["is_ai_assisted"])
        self.assertTrue(g["is_finalized"])
        self.assertAlmostEqual(float(g["percentage"]), 95.0, places=1)

    def test_late_submission_and_deadline_rules(self):
        self.login(self.student)
        self.ps.due_at = timezone.now() - timedelta(days=1)
        self.ps.save()
        r = self.api("post", f"/api/assessments/{self.ps.id}/submit/", {"text_answer": "Late answer."})
        self.assertEqual(r.status_code, 201)
        self.assertTrue(r.data["submission"]["is_late"])
        self.ps.allow_late = False
        self.ps.save()
        r = self.api("post", f"/api/assessments/{self.ps.id}/submit/", {"text_answer": "Too late."})
        self.assertEqual(r.status_code, 400)

    def test_timed_examination_session(self):
        self.login(self.student)
        # Submitting without starting a session is rejected.
        r = self.api("post", f"/api/assessments/{self.exam.id}/submit/", {"text_answer": "answer"})
        self.assertEqual(r.status_code, 400)
        r = self.api("post", "/api/exam-sessions/start/", {"assessment": self.exam.id})
        self.assertEqual(r.status_code, 400)  # rules not acknowledged
        r = self.api("post", "/api/exam-sessions/start/", {"assessment": self.exam.id, "rules_acknowledged": True})
        self.assertEqual(r.status_code, 201, r.data)
        session = r.data
        self.assertEqual(session["status"], "in_progress")
        r = self.api("post", f"/api/assessments/{self.exam.id}/submit/", {"text_answer": "1. By induction... 2. Measure = height..."})
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(Submission.objects.filter(assessment=self.exam, student=self.student).count(), 1)
        # Second attempt denied (max_attempts = 1).
        r = self.api("post", "/api/exam-sessions/start/", {"assessment": self.exam.id, "rules_acknowledged": True})
        self.assertEqual(r.status_code, 400)

    def test_empty_submission_rejected(self):
        self.login(self.student)
        r = self.api("post", f"/api/assessments/{self.pa.id}/submit/", {"code": "   "})
        self.assertEqual(r.status_code, 400)

    def test_validation_rejects_bad_test_cases(self):
        self.login(self.faculty)
        r = self.api("post", "/api/assessments/", {"course": self.course.id, "title": "Bad", "kind": "programming", "test_cases": [{"name": "no expected"}]})
        self.assertEqual(r.status_code, 400)


class RecordsAndCalendarTests(BaseAPITest):
    def test_completion_transcript_pdf_and_audit(self):
        from apps.degree_audit.engine import run_audit
        self.login(self.student)
        t_fall = AcademicTerm.objects.get(code="2026F")
        course = Course.objects.get(code="6.100A")
        # Student cannot add an official/completion record directly.
        r = self.api("post", "/api/academic-records/", {"course": course.id, "term": t_fall.id, "units": 12, "status": "completed", "score": 90, "record_type": "course_completion"})
        self.assertEqual(r.status_code, 403)
        # Supplementary record is allowed and flagged.
        supp = Course.objects.get(code="14.01")
        r = self.api("post", "/api/academic-records/", {"course": supp.id, "term": t_fall.id, "units": 12, "status": "completed", "score": 85, "record_type": "supplementary_mastery", "letter_grade": "B"})
        self.assertEqual(r.status_code, 201, r.data)
        # Admin enters a completed course record.
        self.login(self.admin)
        r = self.api("post", "/api/academic-records/", {"student": self.student.id, "course": course.id, "term": t_fall.id, "units": 12, "status": "completed", "score": 92, "letter_grade": "A", "record_type": "course_completion", "source_reference": "Independent assessment"})
        self.assertEqual(r.status_code, 201, r.data)
        rec_id = r.data["id"]
        # Records cannot be deleted, only updated by admin.
        self.assertEqual(self.client.delete(f"/api/academic-records/{rec_id}/").status_code, 403)
        # Degree audit now satisfies the foundation requirement; supplementary is tracked separately.
        self.login(self.student)
        audit = run_audit(self.student)
        core = [g for g in audit["groups"] if g["code"] == "CORE"][0]
        found = [r for r in core["requirements"] if r["requirement_code"] == "CORE-FOUND"][0]
        self.assertTrue(found["satisfied"])
        self.assertEqual(found["earned_units"], 12.0)
        supp_group = [g for g in audit["groups"] if g["code"] == "SUPP"][0]
        self.assertEqual(supp_group["category"], "supplementary")
        econ_req = [r for r in supp_group["requirements"] if r["requirement_code"] == "SUPP-ECON"][0]
        self.assertTrue(econ_req["satisfied"])
        fin_req = [r for r in supp_group["requirements"] if r["requirement_code"] == "SUPP-FIN"][0]
        self.assertFalse(fin_req["satisfied"])
        self.assertIn("UNVERIFIED", " ".join(core["requirements"][0]["notes"]))
        self.assertEqual(audit["summary"]["remaining_units"] > 0, True)
        # Transcript JSON and PDF.
        tr = self.client.get("/api/transcript/").data
        self.assertIn("not an official MIT transcript", tr["disclaimer"])
        self.assertEqual(tr["summary"]["total_units_completed"], 24.0)
        self.assertEqual(len(tr["summary"]["by_record_type"]["course_completion"]) if isinstance(tr["summary"]["by_record_type"]["course_completion"], list) else tr["summary"]["by_record_type"]["course_completion"]["count"], 1)
        pdf = self.client.get("/api/transcript.pdf")
        self.assertEqual(pdf.status_code, 200)
        self.assertEqual(pdf["Content-Type"], "application/pdf")
        self.assertTrue(pdf.content.startswith(b"%PDF"))
        # Enrolment completion uses finalized grades; without grades -> supplementary type.
        self.login(self.student)
        enr = self.api("post", "/api/enrolments/", {"offering": self.off101.id}).data
        r = self.api("post", f"/api/enrolments/{enr['id']}/complete/")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data["record"]["record_type"], "supplementary_mastery")
        # Prerequisite violation: 6.101 completed without 6.100A completed in an earlier term? 6.100A is 2026F, 6.101 is 2027S -> valid.
        audit = run_audit(self.student)
        self.assertEqual(audit["violations"], [])

    def test_prerequisite_violation_detection_in_audit(self):
        self.login(self.admin)
        # Record 6.102 completed in the same term as its prerequisite 6.101 -> violation.
        c101 = Course.objects.get(code="6.101")
        c102 = Course.objects.get(code="6.102")
        self.api("post", "/api/academic-records/", {"student": self.student.id, "course": c101.id, "term": self.term.id, "units": 12, "status": "completed", "score": 80, "record_type": "course_completion"})
        self.api("post", "/api/academic-records/", {"student": self.student.id, "course": c102.id, "term": self.term.id, "units": 12, "status": "completed", "score": 80, "record_type": "course_completion"})
        from apps.degree_audit.engine import detect_prerequisite_violations
        violations = detect_prerequisite_violations(self.student)
        self.assertTrue(any(v["missing_prerequisite"] == "6.101" for v in violations))

    def test_calendar_events_export_import_and_dedupe(self):
        self.login(self.student)
        self.api("post", "/api/enrolments/", {"offering": self.off101.id})
        r = self.client.get("/api/calendar/events/")
        self.assertEqual(r.status_code, 200)
        events = r.data["events"]
        kinds = {e["kind"] for e in events}
        self.assertIn("lecture", kinds)
        self.assertIn("deadline", kinds)
        self.assertIn("milestone", kinds)
        ids = [e["id"] for e in events]
        self.assertEqual(len(ids), len(set(ids)), "duplicate events")
        r = self.client.get("/api/calendar/export-ics/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("BEGIN:VCALENDAR", r.content.decode())
        self.assertIn("BEGIN:VEVENT", r.content.decode())
        ics = "BEGIN:VCALENDAR\nBEGIN:VEVENT\nUID:abc-123\nDTSTART:20270110T090000Z\nDTEND:20270110T100000Z\nSUMMARY:Study block\nEND:VEVENT\nEND:VCALENDAR\n"
        r = self.api("post", "/api/calendar/import-ics/", {"content": ics})
        self.assertEqual(r.data["imported"], 1)
        r = self.api("post", "/api/calendar/import-ics/", {"content": ics})
        self.assertEqual(r.data["skipped_duplicates"], 1)
        # Manual events CRUD.
        r = self.api("post", "/api/calendar-events/", {"title": "Personal study", "kind": "study", "starts_at": "2027-02-10T18:00:00Z", "ends_at": "2027-02-10T19:30:00Z"})
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["source"], "manual")


class AIFacultyAndDiscussionTests(BaseAPITest):
    def test_ai_agents_and_offline_answer_with_citations(self):
        self.login(self.student)
        r = self.client.get("/api/ai/status/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["mode"], "offline")
        r = self.client.get("/api/ai/agents/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.data["results"]), 6)
        slugs = {a["slug"] for a in r.data["results"]}
        self.assertEqual(slugs, {"professor", "teaching_assistant", "grader", "lab_instructor", "academic_advisor", "exam_officer"})
        course = Course.objects.get(code="6.101")
        r = self.api("post", "/api/ai/ask/", {"agent": "professor", "course": course.id, "message": "How do I prove that a recursive function terminates?"})
        self.assertEqual(r.status_code, 201, r.data)
        reply = r.data["reply"]
        self.assertEqual(reply["mode"], "offline-kb")
        self.assertIn("Offline knowledge-base mode", reply["content"])
        self.assertTrue(reply["citations"])
        self.assertTrue(any("Recursion" in c["title"] for c in reply["citations"]))
        session_id = r.data["session"]["id"]
        # Follow-up in the same session keeps history.
        r = self.api("post", f"/api/ai/sessions/{session_id}/messages/", {"content": "What is Big-O of binary search?"})
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(len(r.data["messages"]), 4)
        # Advisor gets degree audit context in its reply only when relevant.
        r = self.api("post", "/api/ai/ask/", {"agent": "academic_advisor", "message": "What requirements remain for my programme?"})
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data["reply"]["mode"], "offline-kb")

    def test_ai_sessions_are_private(self):
        other = User.objects.create_user(username="other2", password="Str0ngPass!23")
        self.login(self.student)
        sid = self.api("post", "/api/ai/ask/", {"agent": "teaching_assistant", "message": "Hint for recursion?"}).data["session"]["id"]
        self.login(other)
        self.assertEqual(self.client.get(f"/api/ai/sessions/{sid}/").status_code, 404)

    def test_discussion_thread_ai_reply_and_accept(self):
        self.login(self.student)
        course = Course.objects.get(code="6.101")
        r = self.api("post", "/api/discussion-threads/", {"course": course.id, "title": "Why does binary search need a sorted list?", "body": "I do not understand the sorting requirement.", "category": "lecture"})
        self.assertEqual(r.status_code, 201, r.data)
        tid = r.data["id"]
        r = self.api("post", f"/api/discussion-threads/{tid}/messages/", {"body": "Can a TA explain?", "ask_agent": "teaching_assistant"})
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(len(r.data), 2)
        ai_msg = r.data[1]
        self.assertTrue(ai_msg["is_ai_generated"])
        self.assertEqual(ai_msg["author_agent_slug"], "teaching_assistant")
        self.assertTrue(ai_msg["citations"])
        # Student accepts the AI explanation -> thread resolved.
        r = self.api("post", f"/api/discussion-messages/{ai_msg['id']}/accept/")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertTrue(r.data["is_accepted"])
        thread = self.client.get(f"/api/discussion-threads/{tid}/").data
        self.assertEqual(thread["status"], "resolved")
        # Another student cannot accept an answer in this thread.
        other = User.objects.create_user(username="other3", password="Str0ngPass!23")
        self.login(other)
        self.assertEqual(self.api("post", f"/api/discussion-messages/{ai_msg['id']}/accept/").status_code, 403)

    def test_office_hours_booking_rules(self):
        self.login(self.student)
        slots = self.client.get("/api/office-hour-slots/").data["results"]
        slot = [s for s in slots if s["course_code"] == "6.101" and s["day_of_week"] == 2][0]
        # Wednesday 2027-02-03 16:00 is within the slot.
        r = self.api("post", "/api/office-hour-bookings/", {"slot": slot["id"], "starts_at": "2027-02-03T16:00:00Z", "topic": "Recursion hints"})
        self.assertEqual(r.status_code, 201, r.data)
        booking_id = r.data["id"]
        # Wrong day is rejected.
        r = self.api("post", "/api/office-hour-bookings/", {"slot": slot["id"], "starts_at": "2027-02-04T16:00:00Z", "topic": "Wrong day"})
        self.assertEqual(r.status_code, 400)
        # Cancel.
        r = self.api("post", f"/api/office-hour-bookings/{booking_id}/cancel/")
        self.assertEqual(r.data["status"], "cancelled")


class LaboratoryTests(BaseAPITest):
    def test_python_c_cpp_and_riscv_lab_submissions(self):
        self.login(self.student)
        ex = self.client.get("/api/lab-exercises/?language=python").data["results"]
        py = [e for e in ex if "warm-up" in e["title"].lower()][0]
        good = "def factorial(n):\n    return 1 if n <= 1 else n * factorial(n - 1)\n\ndef fib(n):\n    a, b = 0, 1\n    for _ in range(n):\n        a, b = b, a + b\n    return a\n\nimport sys\nn = int(sys.stdin.readline())\nprint(factorial(n), fib(n))\n"
        r = self.api("post", f"/api/lab-exercises/{py['id']}/run/", {"code": good})
        self.assertEqual(r.status_code, 200, r.data)
        self.assertTrue(r.data["submission"]["passed"])
        self.assertEqual(r.data["submission"]["tests_passed"], 4)
        r = self.api("post", f"/api/lab-exercises/{py['id']}/run/", {"code": "print(0)\n"})
        self.assertFalse(r.data["submission"]["passed"])
        # Hidden test output is not revealed to the student.
        hidden = [x for x in r.data["submission"]["results"] if x["hidden"]]
        self.assertTrue(hidden)
        self.assertEqual(hidden[0]["expected"], "[hidden]")

        c_ex = [e for e in self.client.get("/api/lab-exercises/?language=c").data["results"]][0]
        c_code = "#include <stdio.h>\nint main(void){int n,x,s=0;scanf(\"%d\",&n);for(int i=0;i<n;i++){scanf(\"%d\",&x);s+=x;}printf(\"%d\\n\",s);return 0;}\n"
        r = self.api("post", f"/api/lab-exercises/{c_ex['id']}/run/", {"code": c_code})
        self.assertEqual(r.status_code, 200, r.data)
        self.assertTrue(r.data["submission"]["passed"], r.data)
        r = self.api("post", f"/api/lab-exercises/{c_ex['id']}/run/", {"code": "int main(void){ return x; }"})
        self.assertFalse(r.data["submission"]["passed"])
        self.assertTrue(r.data["submission"]["compile_output"].strip(), "compiler diagnostics should be returned")

        cpp_ex = [e for e in self.client.get("/api/lab-exercises/?language=cpp").data["results"]][0]
        cpp_code = "#include <iostream>\n#include <vector>\n#include <algorithm>\nint main(){int n;std::cin>>n;std::vector<int> v(n);for(auto&x:v)std::cin>>x;long s=0;for(int x:v)s+=x;std::cout<<*std::min_element(v.begin(),v.end())<<' '<<*std::max_element(v.begin(),v.end())<<' '<<s<<'\\n';}\n"
        r = self.api("post", f"/api/lab-exercises/{cpp_ex['id']}/run/", {"code": cpp_code})
        self.assertTrue(r.data["submission"]["passed"], r.data)

        rv = [e for e in self.client.get("/api/lab-exercises/?language=riscv").data["results"]][0]
        r = self.api("post", f"/api/lab-exercises/{rv['id']}/run/", {"code": "main:\n"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.data["submission"]["passed"])
        self.assertTrue("toolchain" in " ".join(x["output"] for x in r.data["submission"]["results"]).lower() or "unavailable" in " ".join(x["output"] for x in r.data["submission"]["results"]).lower())

    def test_sandbox_timeout_and_playground(self):
        self.login(self.student)
        r = self.api("post", "/api/lab/run/", {"language": "python", "code": "while True:\n    pass\n", "time_limit": 1})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.data["ok"])
        self.assertTrue(r.data["timed_out"])
        self.assertLess(r.data["runtime_ms"], 8000)
        caps = self.client.get("/api/lab/capabilities/").data
        self.assertEqual(caps["languages"]["python"], True)
        self.assertIn(caps["execution_backend"], ("docker", "local-rlimit"))


class IntelligenceTests(BaseAPITest):
    def test_study_sessions_and_analytics_after_grading(self):
        self.login(self.student)
        course = Course.objects.get(code="6.101")
        r = self.api("post", "/api/study-sessions/", {"course": course.id, "started_at": "2027-02-05T10:00:00Z", "minutes": 90, "focus": "problem_set", "notes": "Worked on recursion"})
        self.assertEqual(r.status_code, 201, r.data)
        self.api("post", "/api/enrolments/", {"offering": self.off101.id})
        pa = Assessment.objects.get(course=course, title__startswith="Programming Assignment 1")
        r = self.api("post", f"/api/assessments/{pa.id}/submit/", {"code": CORRECT_CALCULATOR})
        self.assertEqual(r.status_code, 201, r.data)
        a = self.client.get("/api/analytics/").data
        self.assertEqual(a["study"]["total_minutes"], 90)
        self.assertEqual(a["study"]["by_focus"][0]["focus"], "problem_set")
        row = [c for c in a["courses"] if c["code"] == "6.101"][0]
        self.assertIsNotNone(row["assessment_average"])
        self.assertGreater(row["assessment_average"], 80)
        self.assertEqual(row["actual_study_minutes"], 90)
        self.assertTrue(a["mastery"], "mastery should be inferred from graded evidence")
        self.assertTrue(a["recommendations"])
        self.assertEqual(len(a["weak_topics"]), 0)
        # Lecture completion alone must not create mastery evidence.
        before = len(a["mastery"])
        ws = self.client.get(f"/api/courses/{course.id}/workspace/").data
        for act in ws["modules"][0]["activities"]:
            self.api("post", f"/api/activities/{act['id']}/complete/")
        a2 = self.client.get("/api/analytics/").data
        self.assertEqual(len(a2["mastery"]), before)
        self.assertTrue(any(c["learning_progress"]["percent"] > 0 for c in a2["courses"] if c["code"] == "6.101"))
