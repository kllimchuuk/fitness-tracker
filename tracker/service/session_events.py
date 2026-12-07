import asyncio
import json
from collections.abc import AsyncIterator
from collections.abc import Awaitable
from collections.abc import Callable

from asgiref.sync import sync_to_async

from tracker.models import SetLog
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


def set_log_event(row: SetLog) -> str:
    return format_event("set_log", SetLogSchema.model_validate(row).model_dump_json(), row.id)


def end_event(reason: str | None = None) -> str:
    payload = {"reason": reason} if reason else {}
    return format_event("end", json.dumps(payload, separators=(",", ":")))


class SetLogStream:
    def __init__(self, session_id: int, user_id: int, *, sleep: Sleep, poll_seconds: float, after_id: int, max_polls: int):
        self.session_id = session_id
        self.user_id = user_id
        self.sleep = sleep
        self.poll_seconds = poll_seconds
        self.last_id = after_id
        self.max_polls = max_polls
        self.sessions = get_session_repository()
        self.logs = get_set_log_repository()

    async def ensure_session_exists(self) -> None:
        session = await sync_to_async(self.sessions.get_by_id_and_user)(self.session_id, self.user_id)
        if not session:
            raise ServiceError("Session not found.", code=404)

    async def poll(self) -> tuple[list[SetLog], bool]:
        session = await sync_to_async(self.sessions.get_by_id_and_user)(self.session_id, self.user_id)
        rows = await sync_to_async(list)(self.logs.get_after_id(self.session_id, self.last_id))
        if rows:
            self.last_id = rows[-1].id
        active = session is not None and session.status == WorkoutSession.Status.ACTIVE
        return rows, active

    async def events(self) -> AsyncIterator[str]:
        for poll in range(self.max_polls):
            rows, active = await self.poll()
            for row in rows:
                yield set_log_event(row)
            if not active:
                yield end_event()
                return
            if poll < self.max_polls - 1:
                await self.sleep(self.poll_seconds)
        yield end_event("limit")


async def open_set_log_stream(
    session_id: int,
    user_id: int,
    *,
    sleep: Sleep = asyncio.sleep,
    poll_seconds: float = 1.0,
    after_id: int = 0,
    max_polls: int = MAX_POLLS,
) -> AsyncIterator[str]:
    stream = SetLogStream(session_id, user_id, sleep=sleep, poll_seconds=poll_seconds, after_id=after_id, max_polls=max_polls)
    await stream.ensure_session_exists()
    return stream.events()
