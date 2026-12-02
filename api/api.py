from django.http import HttpRequest
from django.http import JsonResponse
from ninja import NinjaAPI
from ninja.errors import ValidationError

from api.routers import exercises
from api.routers import sessions
from tracker.service.exceptions import ServiceError

api = NinjaAPI(title="Fitness Tracker API", version="1.0.0", urls_namespace="api_v1")
api.add_router("/exercises", exercises.router)
api.add_router("/sessions", sessions.router)


@api.exception_handler(ServiceError)
def service_error(request: HttpRequest, exc: ServiceError) -> JsonResponse:
    return JsonResponse({"detail": str(exc)}, status=exc.code)


@api.exception_handler(ValidationError)
def validation_error(request: HttpRequest, exc: ValidationError) -> JsonResponse:
    return JsonResponse({"detail": "Invalid request", "errors": exc.errors}, status=400)
