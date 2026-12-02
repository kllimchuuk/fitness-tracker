import json

import pytest

from tests.factories.tracker_factories import ExerciseFactory
from tests.factories.tracker_factories import SetLogFactory
from tests.factories.tracker_factories import WorkoutSessionFactory
from tracker.models import SetLog


def post(client, session_id, payload):
    return client.post(f"/api/v1/sessions/{session_id}/sets", data=json.dumps(payload), content_type="application/json")


@pytest.mark.django_db
class TestLogSetApi:
    def payload(self, exercise, **extra):
        return {"exercise_id": exercise.id, "reps": 8, "weight_kg": 60.0, **extra}

    def test_logs_a_set(self, auth_client, active_session, exercise):
        response = post(auth_client, active_session.id, self.payload(exercise, rpe=8.5))
        assert response.status_code == 201
        data = response.json()
        assert data["set_number"] == 1
        assert data["reps"] == 8
        assert data["rpe"] == 8.5
        assert SetLog.objects.filter(session=active_session).count() == 1

    @pytest.mark.parametrize("extra", [{"weight_kg": 60}, {"rpe": 8}, {"rpe": None}, {"weight_kg": 0}])
    def test_valid_integer_and_null_values_are_accepted(self, auth_client, active_session, exercise, extra):
        assert post(auth_client, active_session.id, self.payload(exercise, **extra)).status_code == 201

    def test_requires_auth(self, client, active_session, exercise):
        assert post(client, active_session.id, self.payload(exercise)).status_code == 401

    def test_another_users_session_is_404(self, auth_client, exercise):
        foreign = WorkoutSessionFactory(status="active")
        assert post(auth_client, foreign.id, self.payload(exercise)).status_code == 404

    def test_invisible_exercise_is_404(self, auth_client, active_session, other_exercise):
        assert post(auth_client, active_session.id, self.payload(other_exercise)).status_code == 404

    def test_own_private_exercise_is_allowed(self, auth_client, active_session, owned_exercise):
        assert post(auth_client, active_session.id, self.payload(owned_exercise)).status_code == 201

    def test_archived_exercise_is_allowed(self, auth_client, active_session):
        archived = ExerciseFactory(archived_at="2026-01-01T00:00:00Z")
        assert post(auth_client, active_session.id, self.payload(archived)).status_code == 201

    def test_completed_session_is_400(self, auth_client, completed_session, exercise):
        assert post(auth_client, completed_session.id, self.payload(exercise)).status_code == 400

    @pytest.mark.parametrize("field,value", [("reps", 0), ("reps", 1001), ("weight_kg", -1.0), ("rpe", 5.0)])
    def test_out_of_range_value_is_400(self, auth_client, active_session, exercise, field, value):
        response = post(auth_client, active_session.id, self.payload(exercise, **{field: value}))
        assert response.status_code == 400

    @pytest.mark.parametrize("missing", ["exercise_id", "reps", "weight_kg"])
    def test_missing_field_is_400(self, auth_client, active_session, exercise, missing):
        payload = self.payload(exercise)
        del payload[missing]
        assert post(auth_client, active_session.id, payload).status_code == 400

    def test_wrong_type_is_400(self, auth_client, active_session, exercise):
        response = post(auth_client, active_session.id, self.payload(exercise, reps="many"))
        assert response.status_code == 400


@pytest.mark.django_db
class TestListSetLogsApi:
    def url(self, session_id):
        return f"/api/v1/sessions/{session_id}/sets"

    def test_lists_logs_of_own_session(self, auth_client, active_session, exercise):
        SetLogFactory(session=active_session, exercise=exercise, set_number=1)
        SetLogFactory(session=active_session, exercise=exercise, set_number=2)
        SetLogFactory()
        response = auth_client.get(self.url(active_session.id))
        assert response.status_code == 200
        assert [row["set_number"] for row in response.json()["results"]] == [1, 2]

    def test_requires_auth(self, client, active_session):
        assert client.get(self.url(active_session.id)).status_code == 401

    def test_another_users_session_is_404(self, auth_client):
        assert auth_client.get(self.url(WorkoutSessionFactory().id)).status_code == 404


@pytest.mark.django_db
class TestSetLogStrictTypes:
    @pytest.mark.parametrize(
        "field,value",
        [("reps", "8"), ("weight_kg", "60"), ("reps", True), ("rpe", "8"), ("exercise_id", 1.0)],
    )
    def test_loosely_typed_value_is_400(self, auth_client, active_session, exercise, field, value):
        payload = {"exercise_id": exercise.id, "reps": 8, "weight_kg": 60.0, **{field: value}}
        assert post(auth_client, active_session.id, payload).status_code == 400
        assert SetLog.objects.count() == 0
