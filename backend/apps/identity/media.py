"""Authenticated download helpers for uploaded files.

Files are only served after the caller has been authorised against the owning
database record. The filesystem path always comes from the stored FileField,
never from user input, and must resolve inside MEDIA_ROOT.
"""
import os
from pathlib import Path

from django.conf import settings
from django.core.exceptions import SuspiciousFileOperation
from django.http import FileResponse, Http404

# Roles used across the application for academic staff access.
STAFF_ROLES = ("administrator", "professor", "teaching_assistant", "grader", "laboratory_instructor")


def safe_download_response(file_field, download_name):
    """Return a FileResponse for an authorised FileField, or raise Http404.

    - The path comes from the stored field, not from the request.
    - The resolved path must be inside MEDIA_ROOT (no traversal, no symlink escape).
    - The file is sent as an attachment with a neutral content type and nosniff.
    """
    if not file_field or not getattr(file_field, "name", ""):
        raise Http404("File not found.")
    try:
        path = Path(file_field.path).resolve()
        media_root = Path(settings.MEDIA_ROOT).resolve()
    except (SuspiciousFileOperation, ValueError, NotImplementedError, OSError):
        raise Http404("File not found.")
    if not path.is_relative_to(media_root) or not path.is_file():
        raise Http404("File not found.")

    raw_name = download_name or os.path.basename(file_field.name)
    filename = os.path.basename(str(raw_name).replace("\\", "/")).replace("\r", "").replace("\n", "").strip()
    filename = filename[:200] or "download"

    try:
        handle = open(path, "rb")
    except OSError:
        raise Http404("File not found.")

    response = FileResponse(
        handle,
        as_attachment=True,
        filename=filename,
        content_type="application/octet-stream",
    )
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    return response
