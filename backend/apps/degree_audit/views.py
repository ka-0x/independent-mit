from django.urls import path
from rest_framework.decorators import api_view
from rest_framework.response import Response

from apps.curriculum.models import CurriculumVersion
from .engine import run_audit


@api_view(["GET"])
def degree_audit(request):
    version = None
    if request.query_params.get("curriculum"):
        version = CurriculumVersion.objects.filter(pk=request.query_params["curriculum"]).first()
    return Response(run_audit(request.user, version))


urlpatterns = [path("degree-audit/", degree_audit, name="degree-audit")]
