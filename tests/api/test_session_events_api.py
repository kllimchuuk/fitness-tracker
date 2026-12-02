import asyncio
import json

import pytest
from asgiref.sync import async_to_sync
from asgiref.sync import sync_to_async
from django.db import connections

from tests.factories.tracker_factories import ExerciseFactory
from tests.factories.tracker_factories import SetLogFactory
from tests.factories.tracker_factories import WorkoutSessionFactory
from tracker.models import WorkoutSession
from tracker.service.exceptions import ServiceError
from tracker.service.session_events import open_set_log_stream


async def closing_connections(coroutine):
    try:
        return await coroutine
    finally:
        await sync_to_async(connections.close_all)()


def names(event):
    return next(line for line in event.split("\n") if line.startswith("event: "))


def read(response):
    async def collect():
        return "".join([chunk.decode() async for chunk in response.streaming_content])

    return async_to_sync(collect)()


@pytest.mark.django_db(transaction=True)
class TestSessionEventsApi:
    def url(self, session_id):
        return f"/api/v1/sessions/{session_id}/events"

    def test_streams_existing_logs_and_ends_for_a_completed_session(self, auth_client, completed_session, exercise):
        SetLogFactory(session=completed_session, exercise=exercise, set_number=1, reps=5)
        SetLogFactory(session=completed_session, exercise=exercise, set_number=2, reps=4)
        response = auth_client.get(self.url(completed_session.id))
        assert response.status_code == 200
        assert response["Content-Type"] == "text/event-stream"
        body = read(response)
        assert body.count("event: set_log") == 2
        assert body.rstrip().endswith("event: end\ndata: {}")
        first = body.split("\n\n")[0]
        assert json.loads(first.split("data: ", 1)[1])["reps"] == 5

    def test_last_event_id_skips_logs_already_received(self, auth_client, completed_session, exercise):
        first = SetLogFactory(session=completed_session, exercise=exercise, set_number=1)
        SetLogFactory(session=completed_session, exercise=exercise, set_number=2)
        response = auth_client.get(self.url(completed_session.id), HTTP_LAST_EVENT_ID=str(first.id))
        body = read(response)
        assert body.count("event: set_log") == 1
        assert '"set_number":2' in body

    def test_empty_last_event_id_replays_everything(self, auth_client, completed_session, exercise):
        SetLogFactory(session=completed_session, exercise=exercise, set_number=1)
        response = auth_client.get(self.url(completed_session.id), HTTP_LAST_EVENT_ID="")
        assert response.status_code == 200
        assert read(response).count("event: set_log") == 1

    def test_invalid_last_event_id_is_400(self, auth_client, completed_session):
        response = auth_client.get(self.url(completed_session.id), HTTP_LAST_EVENT_ID="abc")
        assert response.status_code == 400

    def test_requires_auth(self, client, active_session):
        assert client.get(self.url(active_session.id)).status_code == 401

    def test_another_users_session_is_404(self, auth_client):
        assert auth_client.get(self.url(WorkoutSessionFactory().id)).status_code == 404

    def test_unknown_session_is_404(self, auth_client):
        assert auth_client.get(self.url(99999)).status_code == 404


@pytest.mark.django_db(transaction=True)
class TestOpenSetLogStream:
    def collect(self, session_id, user_id, sleep):
        async def run():
            stream = await open_set_log_stream(session_id, user_id, sleep=sleep, poll_seconds=0.01)
            return [event async for event in stream]

        return asyncio.run(closing_connections(run()))

    def test_emits_logs_that_appear_while_the_session_is_active(self, active_session, user):
        exercise = ExerciseFactory()
        calls = []

        async def sleep(seconds):
            calls.append(seconds)
            if len(calls) == 1:
                await sync_to_async(SetLogFactory)(session=active_session, exercise=exercise, set_number=1)
            else:
                await sync_to_async(WorkoutSession.objects.filter(id=active_session.id).update)(
                    status=WorkoutSession.Status.COMPLETED
                )

        events = self.collect(active_session.id, user.id, sleep)
        assert [names(event) for event in events] == ["event: set_log", "event: end"]
        assert calls == [0.01, 0.01]

    def test_does_not_repeat_a_log_it_already_sent(self, active_session, user):
        exercise = ExerciseFactory()
        SetLogFactory(session=active_session, exercise=exercise, set_number=1)
        calls = []

        async def sleep(seconds):
            calls.append(seconds)
            if len(calls) == 2:
                await sync_to_async(WorkoutSession.objects.filter(id=active_session.id).update)(
                    status=WorkoutSession.Status.COMPLETED
                )

        events = self.collect(active_session.id, user.id, sleep)
        assert [names(event) for event in events] == ["event: set_log", "event: end"]

    def test_stream_ends_after_the_poll_limit_even_if_the_session_stays_active(self, active_session, user):
        calls = []

        async def sleep(seconds):
            calls.append(seconds)

        async def run():
            stream = await open_set_log_stream(active_session.id, user.id, sleep=sleep, poll_seconds=0.01, max_polls=3)
            return [event async for event in stream]

        events = asyncio.run(closing_connections(run()))
        assert len(calls) == 2
        assert names(events[-1]) == "event: end"
        assert '"reason":"limit"' in events[-1]

    def test_after_id_skips_logs_up_to_that_id(self, completed_session, user):
        exercise = ExerciseFactory()
        first = SetLogFactory(session=completed_session, exercise=exercise, set_number=1)
        SetLogFactory(session=completed_session, exercise=exercise, set_number=2)

        async def sleep(seconds):
            return None

        async def run():
            stream = await open_set_log_stream(completed_session.id, user.id, sleep=sleep, after_id=first.id)
            return [event async for event in stream]

        events = asyncio.run(closing_connections(run()))
        assert [names(event) for event in events] == ["event: set_log", "event: end"]

    def test_unknown_session_raises_404(self, user):
        async def sleep(seconds):
            return None

        with pytest.raises(ServiceError) as error:
            self.collect(99999, user.id, sleep)
        assert error.value.code == 404
