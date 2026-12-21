"""Helpers for serialising ``Course`` records into JSON-safe snapshots.

The catalogue stores historical ``CourseVersion`` snapshots as JSON.  Django's
default JSON encoder does not know how to serialise every Python value that can
appear on a ``Course`` (for example ``datetime``, ``date``, ``time`` or
``Decimal`` values), so values must be normalised before they are stored.

This module provides a single, deterministic normalisation routine used by
both the web views and the Hydrant synchronization command.
"""

from datetime import date, datetime, time
from decimal import Decimal
from uuid import UUID


class SnapshotSerializationError(TypeError):
    """Raised when a value cannot be represented as JSON in a snapshot."""


def _canonical_sort_key(value):
    """Stable ordering key for normalised snapshot values."""
    return (type(value).__name__, repr(value))


def normalize_snapshot_value(value, path=""):
    """Return a JSON-native, deterministic representation of ``value``.

    ``path`` is used only to build a helpful error message for unsupported
    values.  Nested dictionaries and lists are normalised recursively.
    """
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float, str)):
        return value
    if isinstance(value, Decimal):
        # Preserve the exact decimal value rather than risking float rounding.
        return str(value)
    if isinstance(value, (datetime, date, time)):
        # datetime.isoformat() keeps timezone offsets when present.
        return value.isoformat()
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, (list, tuple, set, frozenset)):
        items = [normalize_snapshot_value(item, f"{path}[{index}]") for index, item in enumerate(value)]
        if isinstance(value, (set, frozenset)):
            # Sets have no defined order. Sort by a canonical key so equivalent
            # sets always produce identical output, even with mixed value types.
            items.sort(key=_canonical_sort_key)
        return items
    if isinstance(value, dict):
        result = {}
        seen_keys = {}
        for key, item in value.items():
            if not isinstance(key, str):
                normalised_key = str(key)
            else:
                normalised_key = key
            if normalised_key in seen_keys and seen_keys[normalised_key] is not key:
                raise SnapshotSerializationError(
                    f"Dictionary key collision at {path or '<root>'}: "
                    f"{key!r} and {seen_keys[normalised_key]!r} both normalise to {normalised_key!r}."
                )
            seen_keys[normalised_key] = key
            result[normalised_key] = normalize_snapshot_value(item, f"{path}.{normalised_key}")
        # Sorted keys give deterministic insertion order.
        return {key: result[key] for key in sorted(result)}
    raise SnapshotSerializationError(
        f"Unsupported value at {path or '<root>'}: {type(value).__name__} "
        f"({value!r}) is not JSON serializable."
    )


def _field_value(course, field):
    if field.is_relation:
        return getattr(course, f"{field.name}_id")
    return getattr(course, field.name)


def course_snapshot(course):
    """Build a normalised snapshot dictionary for ``course``.

    The ``id``, ``created_at`` and ``updated_at`` fields are deliberately
    excluded, matching the historical behaviour of both call sites.
    """
    snapshot = {}
    for field in course._meta.fields:
        if field.name in ("id", "created_at", "updated_at"):
            continue
        snapshot[field.name] = normalize_snapshot_value(
            _field_value(course, field), field.name
        )
    return snapshot
