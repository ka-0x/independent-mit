"""Tests for Hydrant catalogue synchronization."""

from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APITestCase

from apps.catalog.models import CatalogSyncLock, CatalogSyncRun, ClassMeeting, Course, CourseOffering, CourseSection
from apps.curriculum.models import AcademicTerm
from apps.identity.models import User

SOURCE = "apps.catalog.management.commands.sync_mit_catalog.fetch_json"


def hydrant_payload():
    return {
        "termInfo": {
            "urlName": "s27",
            "startDate": "2027-02-01",
            "endDate": "2027-05-11",
        },
        "classes": {
            "6.TEST": {
                "number": "6.TEST",
                "course": "6",
                "name": "Test Course",
                "description": "Hydrant description",
                "prereqs": "6.00",
                "lectureUnits": 3,
                "labUnits": 0,
                "preparationUnits": 9,
                "isVariableUnits": False,
                "inCharge": "Professor Test",
                "virtualStatus": False,
                "tba": False,
                "url": "https://hydrant.mit.edu/6.TEST",
                "lectureSections": [[[[44, 2]], "34-101"]],
                "lectureRawSections": ["34-101/TR/0/11"],
                "recitationSections": [[[[80, 2]], "34-102"], [[[94, 2]], "34-102"]],
                "recitationRawSections": ["34-102/W/0/12", "34-102/W/1/7 PM"],
            },
            "6.ASYNC": {
                "number": "6.ASYNC",
                "course": "6",
                "name": "Async Course",
                "description": "Async description",
                "prereqs": "None",
                "lectureUnits": 0,
                "labUnits": 0,
                "preparationUnits": 0,
                "isVariableUnits": True,
                "inCharge": "",
                "virtualStatus": False,
                "tba": False,
                "url": "",
                "lectureSections": [],
                "recitationSections": [],
            },
        },
    }


class HydrantSyncTests(TestCase):
    @patch(SOURCE, return_value=hydrant_payload())
    def test_initial_sync_creates_sections_and_meetings(self, mock_fetch):
        call_command("sync_mit_catalog", verbosity=0)
        course = Course.objects.get(code="6.TEST")
        self.assertEqual(course.external_source, "hydrant")
        self.assertEqual(course.prerequisite_text, "6.00")
        offering = CourseOffering.objects.get(course=course, term__code="2027S", section="")
        self.assertEqual(offering.sections.count(), 3)
        self.assertEqual(ClassMeeting.objects.filter(offering=offering).count(), 3)
        lecture_section = offering.sections.get(kind=CourseSection.Kind.LECTURE)
        self.assertEqual(lecture_section.meetings.count(), 1)
        self.assertEqual(lecture_section.location, "34-101")

    @patch(SOURCE, return_value=hydrant_payload())
    def test_repeat_sync_does_not_duplicate(self, mock_fetch):
        call_command("sync_mit_catalog", verbosity=0)
        call_command("sync_mit_catalog", verbosity=0)
        course = Course.objects.get(code="6.TEST")
        offering = CourseOffering.objects.get(course=course, term__code="2027S", section="")
        self.assertEqual(Course.objects.filter(code="6.TEST").count(), 1)
        self.assertEqual(offering.sections.count(), 3)
        self.assertEqual(ClassMeeting.objects.filter(offering=offering).count(), 3)
        run = CatalogSyncRun.objects.latest("started_at")
        self.assertEqual(run.counts["courses"]["created"], 0)
        self.assertEqual(run.counts["courses"]["updated"], 0)
        self.assertEqual(run.counts["courses"]["unchanged"], 2)
        self.assertEqual(run.status, CatalogSyncRun.Status.SUCCESS)

    @patch(SOURCE, return_value=hydrant_payload())
    def test_dry_run_makes_no_persistent_changes(self, mock_fetch):
        call_command("sync_mit_catalog", "--dry-run", verbosity=0)
        self.assertEqual(Course.objects.count(), 0)
        self.assertEqual(CourseOffering.objects.count(), 0)
        self.assertEqual(CatalogSyncRun.objects.count(), 0)
        self.assertEqual(AcademicTerm.objects.count(), 0)

    @patch(SOURCE, return_value=hydrant_payload())
    def test_limit_does_not_set_current_term(self, mock_fetch):
        call_command("sync_mit_catalog", "--limit", "1", verbosity=0)
        self.assertEqual(Course.objects.count(), 1)
        term = AcademicTerm.objects.get(code="2027S")
        self.assertFalse(term.is_current)

    @patch(SOURCE, return_value=hydrant_payload())
    def test_failed_record_is_reported_and_not_partially_saved(self, mock_fetch):
        bad_payload = hydrant_payload()
        bad_payload["classes"]["6.BAD"] = {
            "number": "6.BAD",
            "course": "6",
            "name": None,
            "lectureUnits": 0,
            "labUnits": 0,
            "preparationUnits": 0,
            "isVariableUnits": True,
            "lectureSections": [],
            "recitationSections": [],
        }
        mock_fetch.return_value = bad_payload
        call_command("sync_mit_catalog", verbosity=0)
        self.assertFalse(Course.objects.filter(code="6.BAD").exists())
        run = CatalogSyncRun.objects.latest("started_at")
        self.assertEqual(run.status, CatalogSyncRun.Status.SUCCESS_WITH_SKIPS)
        self.assertEqual(run.counts["courses"]["skipped"], 1)
        self.assertEqual(run.counts["courses"]["failed"], 0)
        self.assertEqual(len(run.errors), 1)
        self.assertEqual(run.errors[0]["stage"], "validation")

    @patch(SOURCE, side_effect=Exception("boom"))
    def test_fetch_failure_raises_and_creates_failed_run(self, mock_fetch):
        with self.assertRaises(Exception):
            call_command("sync_mit_catalog", verbosity=0)
        run = CatalogSyncRun.objects.latest("started_at")
        self.assertEqual(run.status, CatalogSyncRun.Status.FAILED)

    def test_concurrent_run_is_rejected(self):
        lock = CatalogSyncLock.objects.create(name="catalog_sync", locked_at=__import__("django.utils.timezone", fromlist=["now"]).now())
        with patch(SOURCE, return_value=hydrant_payload()):
            with self.assertRaises(Exception):
                call_command("sync_mit_catalog", verbosity=0)
        lock.refresh_from_db()
        self.assertIsNotNone(lock.locked_at)

    @patch(SOURCE, return_value=hydrant_payload())
    def test_modified_course_is_updated(self, mock_fetch):
        call_command("sync_mit_catalog", verbosity=0)
        payload = hydrant_payload()
        payload["classes"]["6.TEST"]["description"] = "Changed description"
        mock_fetch.return_value = payload
        call_command("sync_mit_catalog", verbosity=0)
        course = Course.objects.get(code="6.TEST")
        self.assertEqual(course.description, "Changed description")
        run = CatalogSyncRun.objects.latest("started_at")
        self.assertEqual(run.counts["courses"]["updated"], 1)


class CatalogSyncApiTests(APITestCase):
    @patch(SOURCE, return_value=hydrant_payload())
    def setUp(self, mock_fetch):
        call_command("sync_mit_catalog", verbosity=0)
        self.admin = User.objects.create_user(username="admin2", password="Str0ngPass!23")
        self.student = User.objects.create_user(username="student2", password="Str0ngPass!23")

    def test_provenance_is_exposed_and_raw_metadata_is_not(self):
        self.client.force_authenticate(user=self.student)
        response = self.client.get("/api/courses/?search=6.TEST")
        self.assertEqual(response.status_code, 200)
        course = response.data["results"][0]
        self.assertEqual(course["external_source"], "hydrant")
        self.assertEqual(course["external_id"], "6.TEST")
        self.assertNotIn("raw_metadata", course)

    def test_sections_endpoint_works(self):
        self.client.force_authenticate(user=self.student)
        course = Course.objects.get(code="6.TEST")
        offering = CourseOffering.objects.get(course=course, section="")
        response = self.client.get(f"/api/sections/?offering={offering.id}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["results"]), 3)


from decimal import Decimal

from django.core.management import call_command
from django.test import TestCase

from apps.catalog.models import Course, CourseOffering, CourseSection, ClassMeeting, CourseVersion, Prerequisite
from apps.curriculum.models import AcademicTerm, Department


class Stage1CorrectionTests(TestCase):
    SOURCE = "apps.catalog.management.commands.sync_mit_catalog.fetch_json"

    def _sync(self, payload):
        from unittest.mock import patch
        with patch(self.SOURCE, return_value=payload):
            call_command("sync_mit_catalog", verbosity=0)

    def test_protected_independent_course_is_preserved(self):
        from tests.test_catalog_sync import hydrant_payload
        dept = Department.objects.create(code="6", name="EECS")
        course = Course.objects.create(
            code="6.TEST",
            department=dept,
            title="Independent Title",
            description="Independent description",
            units=Decimal("5.00"),
            units_status="known",
            content_origin="independent",
            is_verified=True,
            licence="Original Independent MIT content",
            source_reference="Manual review reference",
            learning_objectives=["objective"],
            syllabus="syllabus",
            assessment_structure="assessment",
            prerequisite_text="Manual prereq",
        )
        self._sync(hydrant_payload())
        course.refresh_from_db()
        self.assertEqual(course.title, "Independent Title")
        self.assertEqual(course.description, "Independent description")
        self.assertEqual(course.units, Decimal("5.00"))
        self.assertEqual(course.content_origin, "independent")
        self.assertTrue(course.is_verified)
        self.assertEqual(course.licence, "Original Independent MIT content")
        self.assertEqual(course.source_reference, "Manual review reference")
        self.assertEqual(course.learning_objectives, ["objective"])
        self.assertEqual(course.syllabus, "syllabus")
        self.assertEqual(course.assessment_structure, "assessment")
        self.assertEqual(course.prerequisite_text, "Manual prereq")

    def test_protected_unverified_placeholder_is_preserved(self):
        from tests.test_catalog_sync import hydrant_payload
        dept = Department.objects.create(code="6", name="EECS")
        Course.objects.create(
            code="6.TEST",
            department=dept,
            title="Placeholder title",
            description="Placeholder description",
            units=Decimal("0.00"),
            content_origin="unverified",
            is_verified=False,
            source_reference="UNVERIFIED — REQUIRES ACADEMIC REVIEW",
        )
        self._sync(hydrant_payload())
        course = Course.objects.get(code="6.TEST")
        self.assertEqual(course.content_origin, "unverified")
        self.assertEqual(course.title, "Placeholder title")
        self.assertEqual(course.description, "Placeholder description")

    def test_first_import_does_not_create_false_version(self):
        from tests.test_catalog_sync import hydrant_payload
        self._sync(hydrant_payload())
        course = Course.objects.get(code="6.TEST")
        self.assertEqual(CourseVersion.objects.filter(course=course).count(), 0)

    def test_subsequent_update_stores_old_values(self):
        from tests.test_catalog_sync import hydrant_payload
        self._sync(hydrant_payload())
        payload = hydrant_payload()
        payload["classes"]["6.TEST"]["description"] = "Changed description"
        self._sync(payload)
        course = Course.objects.get(code="6.TEST")
        self.assertEqual(course.description, "Changed description")
        self.assertEqual(CourseVersion.objects.filter(course=course).count(), 1)
        version = course.versions.first()
        self.assertEqual(version.snapshot["description"], "Hydrant description")

    def test_unchanged_sync_creates_no_version(self):
        from tests.test_catalog_sync import hydrant_payload
        self._sync(hydrant_payload())
        self._sync(hydrant_payload())
        course = Course.objects.get(code="6.TEST")
        self.assertEqual(CourseVersion.objects.filter(course=course).count(), 0)

    def test_variable_units_are_not_zero(self):
        from tests.test_catalog_sync import hydrant_payload
        self._sync(hydrant_payload())
        course = Course.objects.get(code="6.ASYNC")
        self.assertIsNone(course.units)
        self.assertEqual(course.units_status, "variable")

    def test_design_sections_remain_design(self):
        from tests.test_catalog_sync import hydrant_payload
        payload = hydrant_payload()
        payload["classes"]["6.TEST"]["designSections"] = [[[[44, 2]], "34-103"]]
        payload["classes"]["6.TEST"]["designRawSections"] = ["34-103/TR/0/11"]
        self._sync(payload)
        offering = CourseOffering.objects.get(course__code="6.TEST", term__code="2027S")
        design_sections = offering.sections.filter(kind=CourseSection.Kind.DESIGN)
        self.assertEqual(design_sections.count(), 1)
        for meeting in ClassMeeting.objects.filter(section__in=design_sections):
            self.assertNotEqual(meeting.kind, ClassMeeting.Kind.LAB)
            self.assertEqual(meeting.kind, ClassMeeting.Kind.OTHER)

    def test_malformed_records_do_not_crash_sync(self):
        from tests.test_catalog_sync import hydrant_payload
        payload = hydrant_payload()
        payload["classes"][None] = None
        payload["classes"]["6.BAD"] = {
            "number": "6.BAD",
            "course": "6",
            "name": None,
            "lectureUnits": "bad",
            "labUnits": None,
            "preparationUnits": None,
            "isVariableUnits": False,
            "lectureSections": "not-a-list",
            "recitationSections": [],
        }
        self._sync(payload)
        self.assertTrue(Course.objects.filter(code="6.TEST").exists())
        self.assertFalse(Course.objects.filter(code="6.BAD").exists())

    def test_reconciliation_marks_stale_records_inactive(self):
        from tests.test_catalog_sync import hydrant_payload
        self._sync(hydrant_payload())
        offering = CourseOffering.objects.get(course__code="6.TEST", term__code="2027S")
        initial_meetings = ClassMeeting.objects.filter(offering=offering).count()
        payload = hydrant_payload()
        payload["classes"]["6.TEST"]["recitationSections"] = []
        payload["classes"]["6.TEST"]["recitationRawSections"] = []
        self._sync(payload)
        stale_sections = offering.sections.filter(kind=CourseSection.Kind.RECITATION, is_active=False)
        self.assertTrue(stale_sections.exists())
        stale_meetings = ClassMeeting.objects.filter(offering=offering, is_active=False)
        self.assertTrue(stale_meetings.exists())
        self.assertEqual(ClassMeeting.objects.filter(offering=offering).count(), initial_meetings)

    def test_limit_does_not_reconcile(self):
        from tests.test_catalog_sync import hydrant_payload
        self._sync(hydrant_payload())
        offering = CourseOffering.objects.get(course__code="6.TEST", term__code="2027S")
        recitation_before = offering.sections.filter(kind=CourseSection.Kind.RECITATION, is_active=True).count()
        payload = hydrant_payload()
        payload["classes"]["6.TEST"]["recitationSections"] = []
        payload["classes"]["6.TEST"]["recitationRawSections"] = []
        from unittest.mock import patch
        with patch(self.SOURCE, return_value=payload):
            call_command("sync_mit_catalog", "--limit", "1", verbosity=0)
        offering.refresh_from_db()
        recitation_after = offering.sections.filter(kind=CourseSection.Kind.RECITATION, is_active=True).count()
        self.assertEqual(recitation_before, recitation_after)

    def test_dry_run_does_not_reconcile(self):
        from tests.test_catalog_sync import hydrant_payload
        self._sync(hydrant_payload())
        offering = CourseOffering.objects.get(course__code="6.TEST", term__code="2027S")
        before = offering.sections.filter(is_active=True).count()
        payload = hydrant_payload()
        payload["classes"]["6.TEST"]["recitationSections"] = []
        payload["classes"]["6.TEST"]["recitationRawSections"] = []
        from unittest.mock import patch
        with patch(self.SOURCE, return_value=payload):
            call_command("sync_mit_catalog", "--dry-run", verbosity=0)
        offering.refresh_from_db()
        after = offering.sections.filter(is_active=True).count()
        self.assertEqual(before, after)

    def test_prerequisite_text_preserved_and_parsed(self):
        from tests.test_catalog_sync import hydrant_payload
        # ensure prerequisite course exists
        dept = Department.objects.create(code="6", name="EECS")
        Course.objects.create(code="6.00", department=dept, title="Intro", description="d", units=Decimal("12.00"), content_origin="independent")
        payload = hydrant_payload()
        payload["classes"]["6.TEST"]["prereqs"] = "6.00"
        self._sync(payload)
        course = Course.objects.get(code="6.TEST")
        self.assertEqual(course.prerequisite_text, "6.00")
        self.assertTrue(course.prerequisites_verified)
        self.assertEqual(Prerequisite.objects.filter(course=course).count(), 1)

    def test_ambiguous_prerequisite_is_not_invented(self):
        from tests.test_catalog_sync import hydrant_payload
        payload = hydrant_payload()
        payload["classes"]["6.TEST"]["prereqs"] = "6.00 or permission of instructor"
        self._sync(payload)
        course = Course.objects.get(code="6.TEST")
        self.assertEqual(course.prerequisite_text, "6.00 or permission of instructor")
        self.assertFalse(course.prerequisites_verified)
        self.assertEqual(Prerequisite.objects.filter(course=course).count(), 0)


from rest_framework.test import APITestCase
from apps.identity.models import User


class CatalogApiRelationshipTests(APITestCase):
    SOURCE = "apps.catalog.management.commands.sync_mit_catalog.fetch_json"

    def setUp(self):
        from unittest.mock import patch
        from tests.test_catalog_sync import hydrant_payload
        with patch(self.SOURCE, return_value=hydrant_payload()):
            from django.core.management import call_command
            call_command("sync_mit_catalog", verbosity=0)
        self.student = User.objects.create_user(username="relstudent", password="Str0ngPass!23")

    def test_meeting_exposes_section(self):
        from apps.catalog.models import Course, CourseOffering
        course = Course.objects.get(code="6.TEST")
        offering = CourseOffering.objects.get(course=course, section="")
        self.client.force_authenticate(user=self.student)
        response = self.client.get(f"/api/meetings/?offering={offering.id}")
        self.assertEqual(response.status_code, 200)
        self.assertIn("section", response.data["results"][0])


class HydrantSyncFixTests(TestCase):
    SOURCE = "apps.catalog.management.commands.sync_mit_catalog.fetch_json"

    def _payload(self, **overrides):
        p = {
            "termInfo": {
                "urlName": "s27",
                "startDate": "2027-02-01",
                "endDate": "2027-05-11",
            },
            "classes": {
                "6.TEST": {
                    "number": "6.TEST",
                    "course": "6",
                    "name": "Test Course",
                    "description": "Hydrant description",
                    "prereqs": "None",
                    "lectureUnits": 3,
                    "labUnits": 0,
                    "preparationUnits": 9,
                    "isVariableUnits": False,
                    "inCharge": "Professor Test",
                    "virtualStatus": False,
                    "tba": False,
                    "url": "https://hydrant.mit.edu/6.TEST",
                    "lectureSections": [],
                    "recitationSections": [],
                },
            },
        }
        return p

    def _sync(self, payload):
        from unittest.mock import patch
        with patch(self.SOURCE, return_value=payload):
            from django.core.management import call_command
            call_command("sync_mit_catalog", verbosity=0)

    def test_121_char_licence_imports(self):
        from unittest.mock import patch
        from django.core.management import call_command
        payload = self._payload()
        with patch(self.SOURCE, return_value=payload):
            call_command("sync_mit_catalog", verbosity=0)
        self.assertTrue(Course.objects.filter(code="6.TEST").exists())
        from apps.catalog.models import CatalogSyncRun
        run = CatalogSyncRun.objects.latest("started_at")
        self.assertEqual(run.errors, [])
        self.assertEqual(run.counts["courses"]["failed"], 0)

    def test_166_char_instructor_name_not_truncated(self):
        from unittest.mock import patch
        from django.core.management import call_command
        payload = self._payload()
        long_name = "A" * 166
        payload["classes"]["6.TEST"]["inCharge"] = long_name
        with patch(self.SOURCE, return_value=payload):
            call_command("sync_mit_catalog", verbosity=0)
        offering = CourseOffering.objects.get(course__code="6.TEST")
        self.assertEqual(len(offering.instructor_name), 166)
        self.assertEqual(offering.instructor_name, long_name)

    def test_validation_skipped_increments_skipped_only(self):
        from unittest.mock import patch
        from django.core.management import call_command
        payload = self._payload()
        payload["classes"]["6.BAD"] = {
            "number": "6.BAD",
            "course": "6",
            "name": None,
            "lectureUnits": 0,
            "labUnits": 0,
            "preparationUnits": 0,
            "isVariableUnits": True,
            "lectureSections": [],
            "recitationSections": [],
        }
        with patch(self.SOURCE, return_value=payload):
            call_command("sync_mit_catalog", verbosity=0)
        from apps.catalog.models import CatalogSyncRun
        run = CatalogSyncRun.objects.latest("started_at")
        self.assertEqual(run.counts["courses"]["skipped"], 1)
        self.assertEqual(run.counts["courses"]["failed"], 0)

    def test_persistence_failure_increments_failed_only(self):
        from unittest.mock import patch
        from django.core.management import call_command
        payload = self._payload()
        with patch("apps.catalog.models.Course.objects.create", side_effect=Exception("boom")):
            with patch(self.SOURCE, return_value=payload):
                call_command("sync_mit_catalog", verbosity=0)
        from apps.catalog.models import CatalogSyncRun
        run = CatalogSyncRun.objects.latest("started_at")
        self.assertEqual(run.counts["courses"]["failed"], 1)
        self.assertFalse(Course.objects.filter(code="6.TEST").exists())
        c = run.counts["courses"]
        self.assertEqual(c["created"] + c["updated"] + c["unchanged"] + c["skipped"] + c["failed"] + c.get("rolled_back", 0), c["fetched"])

    def test_course_outcomes_sum_to_fetched(self):
        from unittest.mock import patch
        from django.core.management import call_command
        payload = self._payload()
        payload["classes"]["6.BAD"] = {
            "number": "6.BAD",
            "course": "6",
            "name": None,
            "lectureUnits": 0,
            "labUnits": 0,
            "preparationUnits": 0,
            "isVariableUnits": True,
            "lectureSections": [],
            "recitationSections": [],
        }
        with patch(self.SOURCE, return_value=payload):
            call_command("sync_mit_catalog", verbosity=0)
        from apps.catalog.models import CatalogSyncRun
        run = CatalogSyncRun.objects.latest("started_at")
        c = run.counts["courses"]
        self.assertEqual(c["created"] + c["updated"] + c["unchanged"] + c["skipped"] + c["failed"] + c.get("rolled_back", 0), c["fetched"])

    def test_validated_is_separate_metric(self):
        from unittest.mock import patch
        from django.core.management import call_command
        payload = self._payload()
        with patch(self.SOURCE, return_value=payload):
            call_command("sync_mit_catalog", verbosity=0)
        from apps.catalog.models import CatalogSyncRun
        run = CatalogSyncRun.objects.latest("started_at")
        self.assertIn("validated", run.counts["courses"])
        self.assertEqual(run.counts["courses"]["validated"], 1)

    def test_dry_run_no_persistent_changes(self):
        from unittest.mock import patch
        from django.core.management import call_command
        payload = self._payload()
        with patch(self.SOURCE, return_value=payload):
            call_command("sync_mit_catalog", "--dry-run", verbosity=0)
        self.assertEqual(Course.objects.count(), 0)
        self.assertEqual(CourseOffering.objects.count(), 0)
        self.assertEqual(AcademicTerm.objects.count(), 0)

    def test_repeat_sync_reports_unchanged(self):
        from unittest.mock import patch
        from django.core.management import call_command
        payload = self._payload()
        with patch(self.SOURCE, return_value=payload):
            call_command("sync_mit_catalog", verbosity=0)
        with patch(self.SOURCE, return_value=payload):
            call_command("sync_mit_catalog", verbosity=0)
        from apps.catalog.models import CatalogSyncRun
        run = CatalogSyncRun.objects.latest("started_at")
        self.assertEqual(run.counts["courses"]["updated"], 0)
        self.assertEqual(run.counts["courses"]["unchanged"], 1)
        self.assertEqual(run.status, __import__("apps.catalog.models", fromlist=["CatalogSyncRun"]).CatalogSyncRun.Status.SUCCESS)


class HydrantPersistenceFailureTests(TestCase):
    SOURCE = "apps.catalog.management.commands.sync_mit_catalog.fetch_json"

    def _payload(self):
        return {
            "termInfo": {
                "urlName": "s27",
                "startDate": "2027-02-01",
                "endDate": "2027-05-11",
            },
            "classes": {
                "6.TEST": {
                    "number": "6.TEST",
                    "course": "6",
                    "name": "Test Course",
                    "description": "Hydrant description",
                    "prereqs": "None",
                    "lectureUnits": 3,
                    "labUnits": 0,
                    "preparationUnits": 9,
                    "isVariableUnits": False,
                    "inCharge": "Professor Test",
                    "virtualStatus": False,
                    "tba": False,
                    "url": "https://hydrant.mit.edu/6.TEST",
                    "lectureSections": [[[[44, 2]], "34-101"]],
                    "lectureRawSections": ["34-101/TR/0/11"],
                    "recitationSections": [],
                },
            },
        }

    def test_offering_persistence_failure(self):
        from unittest.mock import patch
        from django.core.management import call_command
        payload = self._payload()
        with patch("apps.catalog.models.CourseOffering.objects.create", side_effect=Exception("boom")):
            with patch(self.SOURCE, return_value=payload):
                call_command("sync_mit_catalog", verbosity=0)
        from apps.catalog.models import CatalogSyncRun, CourseOffering
        run = CatalogSyncRun.objects.latest("started_at")
        self.assertEqual(run.counts["offerings"]["failed"], 1)
        self.assertEqual(run.counts["courses"]["rolled_back"], 1)
        self.assertEqual(run.counts["courses"]["failed"], 0)
        self.assertFalse(CourseOffering.objects.exists())
        c = run.counts["offerings"]
        self.assertEqual(c["created"] + c["updated"] + c["unchanged"] + c["skipped"] + c["failed"] + c.get("rolled_back", 0), c["fetched"])

    def test_section_persistence_failure(self):
        from unittest.mock import patch
        from django.core.management import call_command
        payload = self._payload()
        with patch("apps.catalog.models.CourseSection.objects.create", side_effect=Exception("boom")):
            with patch(self.SOURCE, return_value=payload):
                call_command("sync_mit_catalog", verbosity=0)
        from apps.catalog.models import CatalogSyncRun, CourseSection
        run = CatalogSyncRun.objects.latest("started_at")
        self.assertEqual(run.counts["sections"]["failed"], 1)
        self.assertEqual(run.counts["courses"]["rolled_back"], 1)
        self.assertEqual(run.counts["courses"]["failed"], 0)
        self.assertFalse(CourseSection.objects.exists())
        c = run.counts["sections"]
        self.assertEqual(c["created"] + c["updated"] + c["unchanged"] + c["skipped"] + c["failed"] + c.get("rolled_back", 0), c["fetched"])

    def test_meeting_persistence_failure(self):
        from unittest.mock import patch
        from django.core.management import call_command
        payload = self._payload()
        with patch("apps.catalog.models.ClassMeeting.objects.create", side_effect=Exception("boom")):
            with patch(self.SOURCE, return_value=payload):
                call_command("sync_mit_catalog", verbosity=0)
        from apps.catalog.models import CatalogSyncRun, ClassMeeting
        run = CatalogSyncRun.objects.latest("started_at")
        self.assertEqual(run.counts["meetings"]["failed"], 1)
        self.assertEqual(run.counts["courses"]["rolled_back"], 1)
        self.assertEqual(run.counts["courses"]["failed"], 0)
        self.assertFalse(ClassMeeting.objects.exists())
        c = run.counts["meetings"]
        self.assertEqual(c["created"] + c["updated"] + c["unchanged"] + c["skipped"] + c["failed"] + c.get("rolled_back", 0), c["fetched"])

    def test_genuine_constraint_violation(self):
        from unittest.mock import patch
        from django.core.management import call_command
        payload = self._payload()
        # First sync creates the course.
        with patch(self.SOURCE, return_value=payload):
            call_command("sync_mit_catalog", verbosity=0)
        # Second sync: force the importer to think the course does not exist,
        # so it attempts to create a duplicate, triggering a real IntegrityError.
        def empty_qs(*a, **k):
            from apps.catalog.models import Course
            return Course.objects.none()
        with patch("apps.catalog.models.Course.objects.filter", side_effect=empty_qs):
            with patch(self.SOURCE, return_value=payload):
                call_command("sync_mit_catalog", verbosity=0)
        from apps.catalog.models import CatalogSyncRun, Course
        # The original course must still exist (rollback preserved it).
        self.assertTrue(Course.objects.filter(code="6.TEST").exists())
        run = CatalogSyncRun.objects.latest("started_at")
        self.assertEqual(run.counts["courses"]["failed"], 1)


class HydrantAccountingValidationTests(TestCase):
    SOURCE = "apps.catalog.management.commands.sync_mit_catalog.fetch_json"

    def _payload(self):
        return {
            "termInfo": {
                "urlName": "s27",
                "startDate": "2027-02-01",
                "endDate": "2027-05-11",
            },
            "classes": {
                "6.TEST": {
                    "number": "6.TEST",
                    "course": "6",
                    "name": "Test Course",
                    "prereqs": "None",
                    "lectureUnits": 3,
                    "labUnits": 0,
                    "preparationUnits": 9,
                    "isVariableUnits": False,
                    "inCharge": "Professor Test",
                    "virtualStatus": False,
                    "tba": False,
                    "url": "https://hydrant.mit.edu/6.TEST",
                    "lectureSections": [],
                    "recitationSections": [],
                },
            },
        }

    def test_unclassified_record_triggers_validation_error(self):
        from unittest.mock import patch
        from django.core.management import call_command
        from django.core.management.base import CommandError
        payload = self._payload()

        def fake_import(item, term, now, counters=None, observed=None):
            from apps.catalog.management.commands.sync_mit_catalog import _new_counts
            delta = _new_counts()
            delta["courses"]["fetched"] = 1
            # leave all outcomes at 0 -> unclassified
            return delta

        with patch("apps.catalog.management.commands.sync_mit_catalog.import_class", side_effect=fake_import):
            with patch(self.SOURCE, return_value=payload):
                with self.assertRaises(CommandError):
                    call_command("sync_mit_catalog", verbosity=0)

    def test_overcounted_record_triggers_validation_error(self):
        from unittest.mock import patch
        from django.core.management import call_command
        from django.core.management.base import CommandError
        payload = self._payload()

        def fake_import(item, term, now, counters=None, observed=None):
            from apps.catalog.management.commands.sync_mit_catalog import _new_counts
            delta = _new_counts()
            delta["courses"]["fetched"] = 1
            delta["courses"]["skipped"] = 2  # overcount
            return delta

        with patch("apps.catalog.management.commands.sync_mit_catalog.import_class", side_effect=fake_import):
            with patch(self.SOURCE, return_value=payload):
                with self.assertRaises(CommandError):
                    call_command("sync_mit_catalog", verbosity=0)

    def test_normal_import_satisfies_invariants(self):
        from unittest.mock import patch
        from django.core.management import call_command
        payload = self._payload()
        with patch(self.SOURCE, return_value=payload):
            call_command("sync_mit_catalog", verbosity=0)
        from apps.catalog.models import CatalogSyncRun
        run = CatalogSyncRun.objects.latest("started_at")
        for cat in ("courses", "offerings", "sections", "meetings"):
            c = run.counts[cat]
            total = c["created"] + c["updated"] + c["unchanged"] + c["skipped"] + c["failed"] + c.get("rolled_back", 0)
            self.assertEqual(total, c["fetched"])

    def test_validation_skip_satisfies_invariant(self):
        from unittest.mock import patch
        from django.core.management import call_command
        payload = self._payload()
        payload["classes"]["6.BAD"] = {
            "number": "6.BAD",
            "course": "6",
            "name": None,
            "lectureUnits": 0,
            "labUnits": 0,
            "preparationUnits": 0,
            "isVariableUnits": True,
            "lectureSections": [],
            "recitationSections": [],
        }
        with patch(self.SOURCE, return_value=payload):
            call_command("sync_mit_catalog", verbosity=0)
        from apps.catalog.models import CatalogSyncRun
        run = CatalogSyncRun.objects.latest("started_at")
        c = run.counts["courses"]
        self.assertEqual(c["skipped"], 1)
        self.assertEqual(c["created"] + c["updated"] + c["unchanged"] + c["skipped"] + c["failed"] + c.get("rolled_back", 0), c["fetched"])

    def test_dry_run_consistent_accounting(self):
        from unittest.mock import patch
        from django.core.management import call_command
        payload = self._payload()
        with patch(self.SOURCE, return_value=payload):
            call_command("sync_mit_catalog", "--dry-run", verbosity=0)
        from apps.catalog.models import Course
        self.assertEqual(Course.objects.count(), 0)


class HydrantLockExpiryTests(TestCase):
    SOURCE = "apps.catalog.management.commands.sync_mit_catalog.fetch_json"

    def _payload(self):
        return {
            "termInfo": {"urlName": "s27", "startDate": "2027-02-01", "endDate": "2027-05-11"},
            "classes": {
                "6.TEST": {
                    "number": "6.TEST",
                    "course": "6",
                    "name": "Test Course",
                    "prereqs": "None",
                    "lectureUnits": 3,
                    "labUnits": 0,
                    "preparationUnits": 9,
                    "isVariableUnits": False,
                    "inCharge": "Professor Test",
                    "virtualStatus": False,
                    "tba": False,
                    "url": "https://hydrant.mit.edu/6.TEST",
                    "lectureSections": [],
                    "recitationSections": [],
                },
            },
        }

    def test_valid_unexpired_lock_prevents_sync(self):
        from unittest.mock import patch
        from django.core.management import call_command
        from django.core.management.base import CommandError
        from django.utils import timezone as tz
        from datetime import timedelta
        from apps.catalog.models import CatalogSyncLock
        fixed_now = tz.now()
        with patch("apps.catalog.management.commands.sync_mit_catalog.django_timezone.now", return_value=fixed_now):
            CatalogSyncLock.objects.create(name="catalog_sync", locked_at=fixed_now, locked_token="other-token")
            with patch(self.SOURCE, return_value=self._payload()):
                with self.assertRaises(CommandError):
                    call_command("sync_mit_catalog", verbosity=0)
        lock = CatalogSyncLock.objects.get(name="catalog_sync")
        self.assertIsNotNone(lock.locked_at)
        self.assertEqual(lock.locked_token, "other-token")

    def test_expired_lock_can_be_taken_over(self):
        from unittest.mock import patch
        from django.core.management import call_command
        from django.utils import timezone as tz
        from datetime import timedelta
        from apps.catalog.models import CatalogSyncLock, CatalogSyncRun
        fixed_now = tz.now()
        with patch("apps.catalog.management.commands.sync_mit_catalog.django_timezone.now", return_value=fixed_now):
            CatalogSyncLock.objects.create(name="catalog_sync", locked_at=fixed_now - timedelta(minutes=61), locked_token="old-token")
            with patch(self.SOURCE, return_value=self._payload()):
                call_command("sync_mit_catalog", verbosity=0)
        lock = CatalogSyncLock.objects.get(name="catalog_sync")
        self.assertIsNone(lock.locked_at)
        self.assertEqual(lock.locked_token, "")

    def test_previous_token_cannot_release_new_owner_lock(self):
        from unittest.mock import patch
        from django.core.management import call_command
        from django.utils import timezone as tz
        from datetime import timedelta
        from apps.catalog.models import CatalogSyncLock
        fixed_now = tz.now()

        def fetch_side_effect(url):
            # Simulate an intruder taking over the lock mid-run.
            CatalogSyncLock.objects.filter(name="catalog_sync").update(locked_token="intruder-token")
            return self._payload()

        with patch("apps.catalog.management.commands.sync_mit_catalog.django_timezone.now", return_value=fixed_now):
            CatalogSyncLock.objects.create(name="catalog_sync", locked_at=fixed_now - timedelta(minutes=61), locked_token="old-token")
            with patch("apps.catalog.management.commands.sync_mit_catalog.uuid.uuid4") as mock_uuid:
                mock_uuid.return_value.hex = "cmd-token"
                with patch(self.SOURCE, side_effect=fetch_side_effect):
                    call_command("sync_mit_catalog", verbosity=0)
        lock = CatalogSyncLock.objects.get(name="catalog_sync")
        # Command's finally must not have released because token changed.
        self.assertEqual(lock.locked_token, "intruder-token")
        self.assertIsNotNone(lock.locked_at)

    def test_new_owner_can_release_its_own_lock(self):
        from unittest.mock import patch
        from django.core.management import call_command
        from django.utils import timezone as tz
        from datetime import timedelta
        from apps.catalog.models import CatalogSyncLock
        fixed_now = tz.now()
        with patch("apps.catalog.management.commands.sync_mit_catalog.django_timezone.now", return_value=fixed_now):
            CatalogSyncLock.objects.create(name="catalog_sync", locked_at=fixed_now - timedelta(minutes=61), locked_token="old-token")
            with patch(self.SOURCE, return_value=self._payload()):
                call_command("sync_mit_catalog", verbosity=0)
        lock = CatalogSyncLock.objects.get(name="catalog_sync")
        self.assertIsNone(lock.locked_at)
        self.assertEqual(lock.locked_token, "")

    def test_failed_sync_does_not_leave_incorrectly_owned_lock(self):
        from unittest.mock import patch
        from django.core.management import call_command
        from django.core.management.base import CommandError
        from django.utils import timezone as tz
        from datetime import timedelta
        from apps.catalog.models import CatalogSyncLock
        fixed_now = tz.now()
        from apps.catalog.management.commands.sync_mit_catalog import CourseImportError
        with patch("apps.catalog.management.commands.sync_mit_catalog.django_timezone.now", return_value=fixed_now):
            CatalogSyncLock.objects.create(name="catalog_sync", locked_at=fixed_now - timedelta(minutes=61), locked_token="old-token")
            with patch("apps.catalog.management.commands.sync_mit_catalog.import_class", side_effect=CourseImportError("course", "boom")):
                with patch(self.SOURCE, return_value=self._payload()):
                    call_command("sync_mit_catalog", verbosity=0)
        lock = CatalogSyncLock.objects.get(name="catalog_sync")
        self.assertIsNone(lock.locked_at)
        self.assertEqual(lock.locked_token, "")

    def test_lock_expiry_boundary_60_minutes(self):
        from unittest.mock import patch
        from django.core.management import call_command
        from django.core.management.base import CommandError
        from django.utils import timezone as tz
        from datetime import timedelta
        from apps.catalog.models import CatalogSyncLock
        fixed_now = tz.now()
        # Just under 60 minutes: still locked.
        with patch("apps.catalog.management.commands.sync_mit_catalog.django_timezone.now", return_value=fixed_now):
            CatalogSyncLock.objects.create(name="catalog_sync", locked_at=fixed_now - timedelta(minutes=59, seconds=59), locked_token="other-token")
            with patch(self.SOURCE, return_value=self._payload()):
                with self.assertRaises(CommandError):
                    call_command("sync_mit_catalog", verbosity=0)
        lock = CatalogSyncLock.objects.get(name="catalog_sync")
        self.assertEqual(lock.locked_token, "other-token")
        # Exactly 60 minutes: expired, can be taken over.
        lock.locked_at = fixed_now - timedelta(minutes=60)
        lock.locked_token = "other-token"
        lock.save()
        with patch("apps.catalog.management.commands.sync_mit_catalog.django_timezone.now", return_value=fixed_now):
            with patch(self.SOURCE, return_value=self._payload()):
                call_command("sync_mit_catalog", verbosity=0)
        lock.refresh_from_db()
        self.assertIsNone(lock.locked_at)
class HydrantStatusClassificationTests(TestCase):
    SOURCE = "apps.catalog.management.commands.sync_mit_catalog.fetch_json"

    def _payload(self, *, bad=False):
        p = {
            "termInfo": {"urlName": "s27", "startDate": "2027-02-01", "endDate": "2027-05-11"},
            "classes": {
                "6.TEST": {
                    "number": "6.TEST",
                    "course": "6",
                    "name": "Test Course",
                    "prereqs": "None",
                    "lectureUnits": 3,
                    "labUnits": 0,
                    "preparationUnits": 9,
                    "isVariableUnits": False,
                    "inCharge": "Professor Test",
                    "virtualStatus": False,
                    "tba": False,
                    "url": "https://hydrant.mit.edu/6.TEST",
                    "lectureSections": [],
                    "recitationSections": [],
                },
            },
        }
        if bad:
            p["classes"]["6.BAD"] = {
                "number": "6.BAD",
                "course": "6",
                "name": None,
                "lectureUnits": 0,
                "labUnits": 0,
                "preparationUnits": 0,
                "isVariableUnits": True,
                "lectureSections": [],
                "recitationSections": [],
            }
        return p

    def _sync(self, payload, **kw):
        from unittest.mock import patch
        from django.core.management import call_command
        with patch(self.SOURCE, return_value=payload):
            call_command("sync_mit_catalog", verbosity=0, **kw)

    def test_success_status_no_skips(self):
        from apps.catalog.models import CatalogSyncRun
        self._sync(self._payload())
        run = CatalogSyncRun.objects.latest("started_at")
        self.assertEqual(run.status, CatalogSyncRun.Status.SUCCESS)

    def test_success_with_skips_status(self):
        from apps.catalog.models import CatalogSyncRun
        self._sync(self._payload(bad=True))
        run = CatalogSyncRun.objects.latest("started_at")
        self.assertEqual(run.status, CatalogSyncRun.Status.SUCCESS_WITH_SKIPS)
        self.assertEqual(run.counts["courses"]["skipped"], 1)
        self.assertEqual(run.counts["courses"]["failed"], 0)
        self.assertEqual(run.counts["courses"]["rolled_back"], 0)

    def test_partial_status_on_persistence_failure(self):
        from unittest.mock import patch
        from django.core.management import call_command
        from apps.catalog.models import CatalogSyncRun
        payload = self._payload()
        with patch("apps.catalog.models.Course.objects.create", side_effect=Exception("boom")):
            with patch(self.SOURCE, return_value=payload):
                call_command("sync_mit_catalog", verbosity=0)
        run = CatalogSyncRun.objects.latest("started_at")
        self.assertEqual(run.status, CatalogSyncRun.Status.PARTIAL)
        self.assertGreater(run.counts["courses"]["failed"] + run.counts["courses"]["rolled_back"], 0)

    def test_partial_status_on_rolled_back(self):
        from unittest.mock import patch
        from django.core.management import call_command
        from apps.catalog.models import CatalogSyncRun
        payload = self._payload()
        with patch("apps.catalog.models.CourseOffering.objects.create", side_effect=Exception("boom")):
            with patch(self.SOURCE, return_value=payload):
                call_command("sync_mit_catalog", verbosity=0)
        run = CatalogSyncRun.objects.latest("started_at")
        self.assertEqual(run.status, CatalogSyncRun.Status.PARTIAL)
        self.assertEqual(run.counts["courses"]["rolled_back"], 1)
        self.assertNotEqual(run.status, CatalogSyncRun.Status.SUCCESS_WITH_SKIPS)


class ProtectedCourseProvenanceTests(TestCase):
    SOURCE = "apps.catalog.management.commands.sync_mit_catalog.fetch_json"

    def _sync(self, payload):
        from unittest.mock import patch
        with patch(self.SOURCE, return_value=payload):
            call_command("sync_mit_catalog", verbosity=0)

    def test_protected_course_retains_provenance_and_curated_fields(self):
        from tests.test_catalog_sync import hydrant_payload
        from django.utils import timezone

        dept = Department.objects.create(code="6", name="EECS")
        last_synced = timezone.now() - timezone.timedelta(days=1)
        course = Course.objects.create(
            code="6.TEST",
            department=dept,
            title="Independent Title",
            description="Independent description",
            units=Decimal("5.00"),
            units_status="known",
            content_origin="independent",
            is_verified=True,
            licence="Original Independent MIT content",
            source_reference="Manual review reference",
            prerequisite_text="Manual prereq",
            prerequisites_verified=True,
            external_source="",
            external_id="",
            external_url="https://example.com/independent",
            last_synced_at=last_synced,
            raw_metadata={"independent": True},
        )
        self._sync(hydrant_payload())
        course.refresh_from_db()
        self.assertEqual(course.title, "Independent Title")
        self.assertEqual(course.description, "Independent description")
        self.assertEqual(course.units, Decimal("5.00"))
        self.assertEqual(course.units_status, "known")
        self.assertEqual(course.prerequisite_text, "Manual prereq")
        self.assertTrue(course.prerequisites_verified)
        self.assertEqual(course.department, dept)
        self.assertEqual(course.external_source, "")
        self.assertEqual(course.external_id, "")
        self.assertEqual(course.external_url, "https://example.com/independent")
        self.assertEqual(course.last_synced_at, last_synced)
        self.assertEqual(course.raw_metadata, {"independent": True})
        self.assertEqual(course.content_origin, "independent")
        self.assertTrue(course.is_verified)
        self.assertEqual(Prerequisite.objects.filter(course=course).count(), 0)
        self.assertEqual(CourseVersion.objects.filter(course=course).count(), 0)

    def test_hydrant_managed_course_still_updates(self):
        from tests.test_catalog_sync import hydrant_payload
        dept = Department.objects.create(code="6", name="EECS")
        course = Course.objects.create(
            code="6.TEST",
            department=dept,
            title="Old Title",
            description="Old description",
            units=Decimal("1.00"),
            units_status="known",
            content_origin="mit_public",
            is_verified=False,
            external_source="hydrant",
            external_id="6.TEST",
            external_url="https://old.example",
            prerequisite_text="",
            prerequisites_verified=False,
        )
        payload = hydrant_payload()
        payload["classes"]["6.TEST"]["description"] = "New description"
        from unittest.mock import patch
        with patch(self.SOURCE, return_value=payload):
            call_command("sync_mit_catalog", verbosity=0)
        course.refresh_from_db()
        self.assertEqual(course.description, "New description")
        self.assertEqual(course.external_source, "hydrant")
        self.assertEqual(course.external_id, "6.TEST")
        self.assertEqual(course.external_url, "https://hydrant.mit.edu/6.TEST")
        self.assertEqual(CourseVersion.objects.filter(course=course).count(), 1)

    def test_new_hydrant_course_receives_provenance(self):
        from tests.test_catalog_sync import hydrant_payload
        self._sync(hydrant_payload())
        course = Course.objects.get(code="6.TEST")
        self.assertEqual(course.external_source, "hydrant")
        self.assertEqual(course.external_id, "6.TEST")
        self.assertEqual(course.content_origin, "mit_public")
        self.assertFalse(course.is_verified)
        self.assertIsNotNone(course.last_synced_at)


class CourseVersionSnapshotConsistencyTests(TestCase):
    def test_import_uses_shared_course_snapshot(self):
        from apps.catalog.views import import_catalog_payload
        from apps.catalog.snapshot import course_snapshot
        from apps.catalog.models import Course, CourseVersion
        from apps.curriculum.models import Department

        from apps.curriculum.models import Department
        dept = Department.objects.create(code="6", name="EECS")
        payload = {
            "departments": [{"code": "6", "name": "EECS"}],
            "terms": [],
            "courses": [
                {
                    "code": "6.TEST",
                    "title": "Imported Course",
                    "department": dept.pk,
                    "description": "Imported description",
                    "units": "3.00",
                    "learning_objectives": ["objective"],
                }
            ],
            "prerequisites": [],
            "offerings": [],
        }
        result = import_catalog_payload(payload, actor=None)
        self.assertEqual(result["errors"], [])
        course = Course.objects.get(code="6.TEST")
        version = CourseVersion.objects.get(course=course)
        self.assertEqual(version.snapshot, course_snapshot(course))
        import json
        json.dumps(version.snapshot)
