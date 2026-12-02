from django.http import HttpRequest
from django.http import StreamingHttpResponse
from ninja import Header
from ninja import Router
from ninja import Status

from api.auth import async_django_auth
from api.auth import django_auth
from api.schemas import SessionStatusIn
from api.schemas import SetLogIn
from api.schemas import SetLogListOut
from tracker.schemas.set_log_schema import SetLogSchema
from tracker.schemas.workout_session_schema import WorkoutSessionSchema
from tracker.service import set_log as set_log_service
from tracker.service.session import get_session_service
from tracker.service.session_events import open_set_log_stream
from tracker.service.session_events import parse_last_event_id

router = Router(tags=["sessions"])
session_service = get_session_service()


@router.patch("/{session_id}", response=WorkoutSessionSchema, auth=django_auth)
def update_session(request: HttpRequest, session_id: int, payload: SessionStatusIn) -> WorkoutSessionSchema:
    session = session_service.change_status(session_id, request.user.id, payload.status)
    return WorkoutSessionSchema.model_validate(session)


@router.delete("/{session_id}", response={204: None}, auth=django_auth)
def delete_session(request: HttpRequest, session_id: int) -> Status:
    session_service.delete_session(session_id, request.user.id)
    return Status(204, None)


@router.post("/{session_id}/sets", response={201: SetLogSchema}, auth=django_auth)
def log_set(request: HttpRequest, session_id: int, payload: SetLogIn) -> Status:
    return Status(201, set_log_service.log_set(session_id, payload.model_dump(exclude_unset=True), request.user))


@router.get("/{session_id}/sets", response=SetLogListOut, auth=django_auth)
def list_set_logs(request: HttpRequest, session_id: int) -> dict:
    return {"results": set_log_service.list_set_logs(session_id, request.user)}


@router.get("/{session_id}/events", auth=async_django_auth)
async def session_events(
    request: HttpRequest,
    session_id: int,
    last_event_id: str = Header("", alias="Last-Event-ID"),
) -> StreamingHttpResponse:
    stream = await open_set_log_stream(session_id, request.auth.id, after_id=parse_last_event_id(last_event_id))
    response = StreamingHttpResponse(stream, content_type="text/event-stream")
    response["Cache-Control"] = "no-cache"
    response["X-Accel-Buffering"] = "no"
    return response
