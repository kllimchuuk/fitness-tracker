import pytest


@pytest.mark.django_db
class TestOpenApi:
    def test_schema_lists_the_routes(self, client):
        response = client.get("/api/v1/openapi.json")
        assert response.status_code == 200
        paths = response.json()["paths"]
        assert "/api/v1/exercises" in paths
        assert "/api/v1/sessions/{session_id}/sets" in paths
        assert "/api/v1/sessions/{session_id}/events" in paths

    @pytest.mark.parametrize("path", ["/api/exercises/", "/api/exercises/1/", "/sessions/1/delete/"])
    def test_old_json_routes_are_gone(self, auth_client, path):
        assert auth_client.delete(path).status_code in {404, 405}

    def test_old_session_patch_route_is_gone(self, auth_client):
        assert auth_client.patch("/sessions/1/", data="{}", content_type="application/json").status_code == 405
