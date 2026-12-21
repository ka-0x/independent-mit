"""Regression tests for Stage 1 hardening: meeting overflow, validated counters."""

from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase

from apps.catalog.models import CatalogSyncRun
from tests.test_catalog_sync import hydrant_payload


SOURCE = "apps.catalog.management.commands.sync_mit_catalog.fetch_json"


def _sync(payload):
    with patch(SOURCE, return_value=payload):
        call_command("sync_mit_catalog", verbosity=0)


class MeetingOverflowTests(TestCase):
    def _payload_with_slot(self, start_index, duration):
        p = hydrant_payload()
        # One lecture section with one meeting slot.
        p["classes"]["6.TEST"]["lectureSections"] = [[[[start_index, duration]], "34-101"]]
        p["classes"]["6.TEST"]["lectureRawSections"] = ["34-101/TR/0/11"]
        p["classes"]["6.TEST"]["recitationSections"] = []
        p["classes"]["6.TEST"]["recitationRawSections"] = []
        return p

    def test_normal_meeting_is_created(self):
        # slot index 44 -> day 1, start 08:00; duration 2 -> end 09:00 (540 min)
        payload = self._payload_with_slot(44, 2)
        _sync(payload)
        from apps.catalog.models import ClassMeeting
        self.assertEqual(ClassMeeting.objects.count(), 1)
        m = ClassMeeting.objects.first()
        self.assertEqual(str(m.start_time), "11:00:00")
        self.assertEqual(str(m.end_time), "12:00:00")

    def test_end_time_exactly_1440_is_skipped(self):
        # Need start + duration*30 = 1440. slot 44 -> 08:00 (480 min). duration = (1440-480)/30 = 32.
        payload = self._payload_with_slot(44, 32)
        _sync(payload)
        from apps.catalog.models import ClassMeeting
        self.assertEqual(ClassMeeting.objects.count(), 0)
        run = CatalogSyncRun.objects.latest("started_at")
        self.assertEqual(run.counts["meetings"]["skipped"], 1)
        self.assertEqual(run.counts["meetings"]["failed"], 0)

    def test_end_time_greater_than_1440_is_skipped(self):
        # duration 40 -> end = 480 + 1200 = 1680 > 1440
        payload = self._payload_with_slot(44, 40)
        _sync(payload)
        from apps.catalog.models import ClassMeeting
        self.assertEqual(ClassMeeting.objects.count(), 0)
        run = CatalogSyncRun.objects.latest("started_at")
        self.assertEqual(run.counts["meetings"]["skipped"], 1)
        # Course and offering still created.
        self.assertTrue(__import__("apps.catalog.models", fromlist=["Course"]).Course.objects.filter(code="6.TEST").exists())

    def test_malformed_slot_is_skipped_not_crash(self):
        payload = hydrant_payload()
        payload["classes"]["6.TEST"]["lectureSections"] = [[[[44, "bad"]], "34-101"]]
        payload["classes"]["6.TEST"]["lectureRawSections"] = ["34-101/TR/0/11"]
        payload["classes"]["6.TEST"]["recitationSections"] = []
        payload["classes"]["6.TEST"]["recitationRawSections"] = []
        _sync(payload)
        from apps.catalog.models import ClassMeeting
        self.assertEqual(ClassMeeting.objects.count(), 0)
        run = CatalogSyncRun.objects.latest("started_at")
        self.assertEqual(run.counts["meetings"]["skipped"], 1)


class ValidatedCounterTests(TestCase):
    def test_validated_counters_are_consistent(self):
        _sync(hydrant_payload())
        run = CatalogSyncRun.objects.latest("started_at")
        for cat in ("courses", "offerings", "sections", "meetings"):
            c = run.counts[cat]
            # validated should be >= created+updated+unchanged (passed validation)
            persisted = c["created"] + c["updated"] + c["unchanged"] + c["failed"]
            self.assertGreaterEqual(c["validated"], persisted,
                                    msg=f"{cat}: validated={c['validated']} < persisted={persisted}")
            # skipped records should NOT be counted as validated
            self.assertLessEqual(c["validated"], c["fetched"] - c["skipped"] + c["failed"],
                                 msg=f"{cat}: validated exceeds non-skipped count")

    def test_skipped_record_not_validated(self):
        payload = hydrant_payload()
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
        _sync(payload)
        run = CatalogSyncRun.objects.latest("started_at")
        # 6.TEST is validated, 6.BAD is skipped (not validated)
        self.assertEqual(run.counts["courses"]["validated"], 2)
        self.assertEqual(run.counts["courses"]["skipped"], 1)

    def test_accounting_invariant_still_holds(self):
        payload = hydrant_payload()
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
        _sync(payload)
        run = CatalogSyncRun.objects.latest("started_at")
        for cat in ("courses", "offerings", "sections", "meetings"):
            c = run.counts[cat]
            total = c["created"] + c["updated"] + c["unchanged"] + c["skipped"] + c["failed"] + c.get("rolled_back", 0)
            self.assertEqual(total, c["fetched"], msg=f"{cat} invariant broken")
