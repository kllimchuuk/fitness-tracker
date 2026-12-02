import pytest

from tests.factories.tracker_factories import ExerciseFactory


@pytest.mark.django_db
class TestArchiveApi:
    def archive(self, client, exercise_id):
        return client.post(f"/api/v1/exercises/{exercise_id}/archive")

    def unarchive(self, client, exercise_id):
        return client.post(f"/api/v1/exercises/{exercise_id}/unarchive")

    def test_owner_archives_own_exercise(self, auth_client, owned_exercise):
        response = self.archive(auth_client, owned_exercise.id)
        assert response.status_code == 200
        assert response.json()["archived_at"] is not None
        owned_exercise.refresh_from_db()
        assert owned_exercise.archived_at is not None

    def test_staff_archives_system_exercise(self, staff_client, exercise):
        assert self.archive(staff_client, exercise.id).status_code == 200

    def test_non_staff_cannot_archive_system_exercise(self, auth_client, exercise):
        assert self.archive(auth_client, exercise.id).status_code == 403
        exercise.refresh_from_db()
        assert exercise.archived_at is None

    def test_invisible_exercise_is_404(self, auth_client, other_exercise):
        assert self.archive(auth_client, other_exercise.id).status_code == 404

    def test_unknown_exercise_is_404(self, auth_client):
        assert self.archive(auth_client, 99999).status_code == 404

    def test_requires_auth(self, client, exercise):
        assert self.archive(client, exercise.id).status_code == 401

    def test_unarchive_restores_exercise(self, auth_client, user):
        archived = ExerciseFactory(owner=user, archived_at="2026-01-01T00:00:00Z")
        response = self.unarchive(auth_client, archived.id)
        assert response.status_code == 200
        assert response.json()["archived_at"] is None

    def test_non_staff_cannot_unarchive_system_exercise(self, auth_client):
        archived = ExerciseFactory(archived_at="2026-01-01T00:00:00Z")
        assert self.unarchive(auth_client, archived.id).status_code == 403

    def test_unarchive_invisible_exercise_is_404(self, auth_client, other_exercise):
        assert self.unarchive(auth_client, other_exercise.id).status_code == 404

    def test_unarchive_requires_auth(self, client, exercise):
        assert self.unarchive(client, exercise.id).status_code == 401
