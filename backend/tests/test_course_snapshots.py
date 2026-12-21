"""Regression tests for course snapshot and metadata serialization."""

import json
from datetime import date, datetime, time, timezone
from decimal import Decimal
from uuid import uuid4

from django.test import TestCase

from apps.catalog.models import Course
from apps.curriculum.models import Department
from apps.catalog.snapshot import (
    SnapshotSerializationError,
    course_snapshot,
    normalize_snapshot_value,
)


class CourseSnapshotSerializationTests(TestCase):
    def test_datetime_value(self):
        value = datetime(2026, 1, 2, 3, 4, 5)
        self.assertEqual(normalize_snapshot_value(value), "2026-01-02T03:04:05")

    def test_date_value(self):
        value = date(2026, 1, 2)
        self.assertEqual(normalize_snapshot_value(value), "2026-01-02")

    def test_time_value(self):
        value = time(3, 4, 5)
        self.assertEqual(normalize_snapshot_value(value), "03:04:05")

    def test_timezone_aware_datetime_value(self):
        value = datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc)
        self.assertEqual(normalize_snapshot_value(value), value.isoformat())
        self.assertIn("+00:00", normalize_snapshot_value(value))

    def test_nested_metadata(self):
        value = {
            "when": datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc),
            "items": [date(2026, 1, 2), {"t": time(3, 4, 5)}],
        }
        result = normalize_snapshot_value(value)
        self.assertEqual(result["when"], "2026-01-02T03:04:05+00:00")
        self.assertEqual(result["items"][0], "2026-01-02")
        self.assertEqual(result["items"][1]["t"], "03:04:05")
        json.dumps(result)

    def test_repeated_serialization_is_stable(self):
        value = {
            "when": datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc),
            "items": [date(2026, 1, 2), time(3, 4, 5)],
        }
        first = normalize_snapshot_value(value)
        second = normalize_snapshot_value(value)
        self.assertEqual(first, second)
        self.assertEqual(json.dumps(first, sort_keys=True), json.dumps(second, sort_keys=True))

    def test_decimal_is_preserved(self):
        self.assertEqual(normalize_snapshot_value(Decimal("12.34")), "12.34")

    def test_uuid_is_supported(self):
        value = uuid4()
        self.assertEqual(normalize_snapshot_value(value), str(value))

    def test_unsupported_value_raises_explicit_error(self):
        with self.assertRaises(TypeError):
            normalize_snapshot_value(object())
        try:
            normalize_snapshot_value(object())
        except SnapshotSerializationError as exc:
            self.assertIn("Unsupported value", str(exc))

    def test_course_snapshot_is_json_serializable(self):
        department = Department.objects.create(code="6", name="EECS")
        course = Course.objects.create(
            code="6.SNAP",
            department=department,
            title="Snapshot Course",
            description="Description",
            units=Decimal("5.00"),
        )
        # Simulate non-JSON-native metadata present in memory without persisting it.
        course.raw_metadata = {"nested": {"at": datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc)}}
        snapshot = course_snapshot(course)
        self.assertEqual(snapshot["code"], "6.SNAP")
        self.assertEqual(snapshot["units"], "5.00")
        self.assertEqual(snapshot["raw_metadata"]["nested"]["at"], "2026-01-02T03:04:05+00:00")
        json.dumps(snapshot)

    def test_snapshot_comparison_detects_change(self):
        department = Department.objects.create(code="6", name="EECS")
        course = Course.objects.create(
            code="6.CHANGE",
            department=department,
            title="Original",
            description="Original description",
            units=Decimal("5.00"),
        )
        before = course_snapshot(course)
        course.title = "Changed"
        course.description = "Changed description"
        after = course_snapshot(course)
        self.assertNotEqual(before, after)
        self.assertNotEqual(before["title"], after["title"])
        self.assertNotEqual(before["description"], after["description"])

    def test_existing_snapshots_remain_valid_json(self):
        from apps.catalog.models import CourseVersion

        for version in CourseVersion.objects.all():
            json.dumps(version.snapshot)


class SnapshotNormalizerEdgeCaseTests(TestCase):
    def test_equivalent_sets_are_deterministic(self):
        first = normalize_snapshot_value({1, 2, 3})
        second = normalize_snapshot_value({3, 1, 2})
        self.assertEqual(first, second)
        self.assertEqual(first, [1, 2, 3])

    def test_mixed_type_sets_are_deterministic(self):
        value = {1, "a", None, True}
        result = normalize_snapshot_value(value)
        self.assertEqual(result, normalize_snapshot_value(set(value)))
        # Stable ordering is by type name then repr.
        self.assertEqual(result, sorted(result, key=lambda item: (type(item).__name__, repr(item))))

    def test_frozenset_is_supported(self):
        self.assertEqual(normalize_snapshot_value(frozenset([3, 1, 2])), [1, 2, 3])

    def test_dictionary_key_collision_raises(self):
        with self.assertRaises(SnapshotSerializationError):
            normalize_snapshot_value({1: "integer key", "1": "string key"})

    def test_nested_sets_and_dicts_are_normalised(self):
        value = {"items": {frozenset([2, 1]), frozenset([4, 3])}}
        result = normalize_snapshot_value(value)
        self.assertEqual(result["items"], [[1, 2], [3, 4]])
        json.dumps(result)

    def test_source_objects_are_not_mutated(self):
        original = {"when": datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc), "items": [date(2026, 1, 2)]}
        original_copy = {"when": original["when"], "items": list(original["items"])}
        normalize_snapshot_value(original)
        self.assertEqual(original, original_copy)
        self.assertEqual(original["items"], [date(2026, 1, 2)])
