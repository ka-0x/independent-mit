from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path


def health(_request):
    return JsonResponse({"status": "ok", "service": "independent-mit", "version": "1.0.0"})


urlpatterns = [
    path("api/health/", health, name="health"),
    path("admin/", admin.site.urls),
    path("api/", include("apps.identity.urls")),
    path("api/", include("apps.curriculum.urls")),
    path("api/", include("apps.catalog.urls")),
    path("api/", include("apps.degree_audit.urls")),
    path("api/", include("apps.academic_planner.urls")),
    path("api/", include("apps.class_planner.urls")),
    path("api/", include("apps.calendar.urls")),
    path("api/", include("apps.learning.urls")),
    path("api/", include("apps.assessment.urls")),
    path("api/", include("apps.ai_faculty.urls")),
    path("api/", include("apps.laboratories.urls")),
    path("api/", include("apps.records.urls")),
    path("api/", include("apps.discussions.urls")),
    path("api/", include("apps.intelligence.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
