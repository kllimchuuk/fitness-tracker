import asyncio
import json
from collections.abc import AsyncIterator
from collections.abc import Awaitable
from collections.abc import Callable

from asgiref.sync import sync_to_async

from tracker.models import WorkoutSession
from tracker.repository.session import get_session_repository
from tracker.repository.set_log import get_set_log_repository
from tracker.schemas.set_log_schema import SetLogSchema

from .exceptions import ServiceError

Sleep = Callable[[float], Awaitable[None]]

MAX_POLLS = 300


def parse_last_event_id(value: str) -> int:
    if not value:
        return 0
    if not value.isdigit():
        raise ServiceError("Last-Event-ID must be a non-negative integer", code=400)
    return int(value)


def format_event(event: str, data: str, event_id: int | None = None) -> str:
    id_line = f"id: {event_id}\n" if event_id is not None else ""
    return f"{id_line}event: {event}\ndata: {data}\n\n"


async def open_set_log_stream(
    session_id: int,
    user_id: int,
    *,
    sleep: Sleep = asyncio.sleep,
    poll_seconds: float = 1.0,
    after_id: int = 0,
    max_polls: int = MAX_POLLS,
) -> AsyncIterator[str]:
    sessions = get_session_repository()
    logs = get_set_log_repository()

    session = await sync_to_async(sessions.get_by_id_and_user)(session_id, user_id)
    if not session:
        raise ServiceError("Session not found.", code=404)

    async def events() -> AsyncIterator[str]:
        last_id = after_id
        for poll in range(max_polls):
            current = await sync_to_async(sessions.get_by_id_and_user)(session_id, user_id)
            fresh = await sync_to_async(list)(logs.get_after_id(session_id, last_id))
            for row in fresh:
                last_id = row.id
                yield format_event("set_log", SetLogSchema.model_validate(row).model_dump_json(), row.id)
            if current is None or current.status != WorkoutSession.Status.ACTIVE:
                yield format_event("end", json.dumps({}))
                return
            if poll < max_polls - 1:
                await sleep(poll_seconds)
        yield format_event("end", json.dumps({"reason": "limit"}, separators=(",", ":")))

    return events()
