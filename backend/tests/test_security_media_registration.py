"""Security tests for authenticated media downloads and disabled registration."""
import os
import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import Client, override_settings
from urllib.parse import urlparse

from rest_framework.test import APITestCase

from apps.assessment.models import Assessment, Submission, SubmissionFile
from apps.catalog.models import Course, CourseOffering
from apps.curriculum.models import AcademicTerm
from apps.identity.models import Role, StudentProfile
from apps.learning.models import Enrolment, Resource

User = get_user_model()


class MediaTestBase(APITestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.mkdtemp(prefix="imit-media-test-")
        cls.media_root = os.path.join(cls._tmp, "media")
        os.makedirs(cls.media_root, exist_ok=True)
        cls._media_override = override_settings(MEDIA_ROOT=cls.media_root)
        cls._media_override.enable()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls._media_override.disable()
        shutil.rmtree(cls._tmp, ignore_errors=True)

    @classmethod
    def setUpTestData(cls):
        call_command("seed_academic", verbosity=0)
        cls.student = User.objects.get(username="student")
        cls.faculty = User.objects.get(username="faculty")
        cls.admin = User.objects.get(username="admin")
        cls.other = User.objects.create_user(username="otherstudent", password="OtherPass!234", email="other@example.org")
        cls.other.roles.add(Role.objects.get(slug="student"))
        StudentProfile.objects.create(user=cls.other, student_number="IMIT-OTHER-1")

        cls.course = Course.objects.get(code="6.101")
        cls.term = AcademicTerm.objects.get(code="2027S")
        cls.offering = CourseOffering.objects.get(course=cls.course, term=cls.term, section="1")
        cls.enrolment = Enrolment.objects.create(student=cls.student, offering=cls.offering)

        cls.resource = Resource.objects.create(
            course=cls.course, title="Week 1 notes", kind="document",
            file=SimpleUploadedFile("notes.txt", b"course notes content"),
            uploaded_by=cls.faculty,
        )
        cls.link_resource = Resource.objects.create(
            course=cls.course, title="External link", kind="link", url="https://example.org/notes", uploaded_by=cls.faculty,
        )
        cls.assessment = Assessment.objects.get(course=cls.course, title__startswith="Programming Assignment 1")
        cls.submission = Submission.objects.create(assessment=cls.assessment, student=cls.student, attempt_number=1)
        cls.submission_file = SubmissionFile.objects.create(
            submission=cls.submission, file=SimpleUploadedFile("answer.pdf", b"student answer content"),
            filename="answer.pdf", size=22, kind="pdf",
        )

    def login(self, user):
        self.client.force_authenticate(user=user)

    def logout(self):
        self.client.force_authenticate(user=None)


class MediaAccessTests(MediaTestBase):
    def resource_url(self, pk=None):
        return f"/api/media/resources/{pk or self.resource.pk}/"

    def submission_url(self, pk=None):
        return f"/api/media/submissions/{pk or self.submission_file.pk}/"

    def test_anonymous_downloads_return_401(self):
        self.logout()
        self.assertEqual(self.client.get(self.resource_url()).status_code, 401)
        self.assertEqual(self.client.get(self.submission_url()).status_code, 401)

    def test_enrolled_student_can_download_course_resource(self):
        self.login(self.student)
        r = self.client.get(self.resource_url())
        self.assertEqual(r.status_code, 200)
        body = b"".join(r.streaming_content)
        self.assertEqual(body, b"course notes content")
        self.assertEqual(r["Content-Type"], "application/octet-stream")
        self.assertEqual(r["X-Content-Type-Options"], "nosniff")
        self.assertIn("attachment", r["Content-Disposition"])
        self.assertIn("notes.txt", r["Content-Disposition"])
        # No absolute server filesystem path in headers or body.
        self.assertNotIn(self.media_root, r["Content-Disposition"])
        self.assertNotIn(self.media_root, body.decode("utf-8", "ignore"))

    def test_non_enrolled_student_cannot_download_course_resource(self):
        self.login(self.other)
        self.assertEqual(self.client.get(self.resource_url()).status_code, 403)

    def test_instructor_and_administrator_can_download_course_resource(self):
        self.login(self.faculty)
        self.assertEqual(self.client.get(self.resource_url()).status_code, 200)
        self.login(self.admin)
        self.assertEqual(self.client.get(self.resource_url()).status_code, 200)

    def test_resource_without_file_returns_404(self):
        self.login(self.student)
        self.assertEqual(self.client.get(self.resource_url(self.link_resource.pk)).status_code, 404)

    def test_submission_file_owner_can_download(self):
        self.login(self.student)
        r = self.client.get(self.submission_url())
        self.assertEqual(r.status_code, 200)
        self.assertEqual(b"".join(r.streaming_content), b"student answer content")
        self.assertIn("attachment", r["Content-Disposition"])
        self.assertIn("answer.pdf", r["Content-Disposition"])

    def test_other_student_cannot_download_submission_file(self):
        self.login(self.other)
        self.assertEqual(self.client.get(self.submission_url()).status_code, 403)

    def test_instructor_and_administrator_can_download_submission_file(self):
        self.login(self.faculty)
        self.assertEqual(self.client.get(self.submission_url()).status_code, 200)
        self.login(self.admin)
        self.assertEqual(self.client.get(self.submission_url()).status_code, 200)

    def test_nonexistent_files_return_404(self):
        self.login(self.student)
        self.assertEqual(self.client.get(self.resource_url(999999)).status_code, 404)
        self.assertEqual(self.client.get(self.submission_url(999999)).status_code, 404)

    def test_path_traversal_and_filename_manipulation_are_rejected(self):
        # A stored name that tries to escape MEDIA_ROOT must never be served.
        outside = os.path.join(self._tmp, "outside-secret.txt")
        with open(outside, "w", encoding="utf-8") as fh:
            fh.write("TOP SECRET OUTSIDE MEDIA ROOT")
        bad = Resource.objects.create(
            course=self.course, title="bad path", kind="document",
            file="../outside-secret.txt", uploaded_by=self.faculty,
        )
        self.login(self.student)
        r = self.client.get(self.resource_url(bad.pk))
        self.assertEqual(r.status_code, 404)
        self.assertNotIn(b"TOP SECRET", b"".join(r.streaming_content) if r.streaming else b"")

        # URL traversal attempts do not reach any file.
        for path in (
            "/api/media/resources/../../../../etc/passwd",
            "/api/media/resources/%2e%2e/%2e%2e/etc/passwd",
            "/api/media/submissions/../../../../etc/passwd",
            "/api/media/resources/1/?file=../../../../etc/passwd",
        ):
            resp = self.client.get(path)
            self.assertIn(resp.status_code, (200, 400, 404))
            if resp.status_code == 200:
                # Only the authorised resource is returned; the query parameter is ignored.
                self.assertEqual(b"".join(resp.streaming_content), b"course notes content")

    def test_direct_media_path_is_not_served(self):
        self.login(self.student)
        r = self.client.get(f"/media/{self.resource.file.name}")
        self.assertEqual(r.status_code, 404)

    def test_serializers_return_authenticated_endpoint_not_media_path(self):
        self.login(self.student)
        r = self.client.get(f"/api/resources/?course={self.course.pk}")
        self.assertEqual(r.status_code, 200)
        rows = r.data["results"] if isinstance(r.data, dict) else r.data
        row = next(x for x in rows if x["id"] == self.resource.pk)
        self.assertEqual(urlparse(row["file_url"]).path, f"/api/media/resources/{self.resource.pk}/")

        r = self.client.get(f"/api/submissions/{self.submission.pk}/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["files"][0]["url"], f"/api/media/submissions/{self.submission_file.pk}/")


class RegistrationSecurityTests(MediaTestBase):
    @override_settings(ALLOW_PUBLIC_REGISTRATION=False)
    def test_anonymous_registration_is_rejected_in_production_mode(self):
        before = User.objects.count()
        r = self.client.post(
            "/api/auth/register/",
            {"username": "newpublic", "password": "Str0ngPass!234", "email": "new@example.org"},
            format="json",
        )
        self.assertEqual(r.status_code, 403)
        self.assertIn("disabled", str(r.data.get("detail", "")).lower())
        self.assertEqual(User.objects.count(), before)
        self.assertFalse(User.objects.filter(username="newpublic").exists())

    @override_settings(ALLOW_PUBLIC_REGISTRATION=False)
    def test_existing_users_can_still_log_in(self):
        r = self.client.post("/api/auth/login/", {"username": "student", "password": "StudentPass123!"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertIn("access", r.data)
        self.assertEqual(r.data["user"]["username"], "student")

    @override_settings(ALLOW_PUBLIC_REGISTRATION=False)
    def test_existing_accounts_and_enrolments_remain_intact(self):
        self.assertTrue(User.objects.filter(username="student").exists())
        self.assertTrue(Enrolment.objects.filter(pk=self.enrolment.pk, student=self.student).exists())
        self.assertTrue(StudentProfile.objects.filter(user=self.student).exists())

    @override_settings(ALLOW_PUBLIC_REGISTRATION=False)
    def test_registration_cannot_be_bypassed_through_alternate_routes(self):
        before = User.objects.count()
        # Anonymous access to the admin user API is refused.
        r = self.client.post("/api/users/", {"username": "bypass1", "email": "b1@example.org"}, format="json")
        self.assertEqual(r.status_code, 401)
        # Missing trailing slash must not create an account.
        r = self.client.post(
            "/api/auth/register",
            {"username": "bypass2", "password": "Str0ngPass!234", "email": "b2@example.org"},
            format="json",
        )
        self.assertNotEqual(r.status_code, 201)
        # GET on the registration endpoint is not allowed.
        self.assertEqual(self.client.get("/api/auth/register/").status_code, 405)
        # Login endpoint never creates accounts.
        self.client.post("/api/auth/login/", {"username": "bypass3", "password": "Str0ngPass!234"}, format="json")
        self.assertEqual(User.objects.count(), before)
        self.assertFalse(User.objects.filter(username__startswith="bypass").exists())

    @override_settings(ALLOW_PUBLIC_REGISTRATION=False)
    def test_administrator_can_create_account_through_django_admin(self):
        superuser = User.objects.create_superuser(username="rootadmin", password="RootAdminPass!234", email="root@example.org")
        admin_client = Client()
        admin_client.force_login(superuser)
        self.assertEqual(admin_client.get("/admin/identity/user/add/").status_code, 200)
        r = admin_client.post(
            "/admin/identity/user/add/",
            {
                "username": "provisionedstudent",
                "usable_password": "true",
                "password1": "ProvisionedPass!234",
                "password2": "ProvisionedPass!234",
                "is_active": "on",
                "_save": "Save",
            },
        )
        self.assertEqual(r.status_code, 302, getattr(r, "context_data", {}).get("adminform") and r.context_data["adminform"].form.errors)
        created = User.objects.get(username="provisionedstudent")
        self.assertTrue(created.check_password("ProvisionedPass!234"))
        # The new account can log in through the normal API.
        r = self.client.post("/api/auth/login/", {"username": "provisionedstudent", "password": "ProvisionedPass!234"}, format="json")
        self.assertEqual(r.status_code, 200)

    @override_settings(ALLOW_PUBLIC_REGISTRATION=False)
    def test_administrator_can_create_account_through_admin_api(self):
        self.login(self.admin)
        r = self.client.post("/api/users/", {"username": "apicreated", "email": "api@example.org"}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertTrue(User.objects.filter(username="apicreated").exists())
        # Role assignment still works for administrators.
        r = self.client.post(f"/api/users/{User.objects.get(username='apicreated').pk}/set_roles/", {"roles": ["student"]}, format="json")
        self.assertEqual(r.status_code, 200)
