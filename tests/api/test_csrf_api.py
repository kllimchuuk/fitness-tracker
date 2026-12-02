import json

import pytest
from django.middleware.csrf import _get_new_csrf_string
from django.test import Client

from tests.factories.user_factory import UserFactory


def csrf_client(user=None):
    client = Client(enforce_csrf_checks=True)
    if user is not None:
        client.force_login(user)
    return client


def with_token(client):
    token = _get_new_csrf_string()
    client.cookies["csrftoken"] = token
    return {"HTTP_X_CSRFTOKEN": token}


@pytest.mark.django_db
class TestCsrfOnSessionAuth:
    body = json.dumps({"name": "Row", "type": "strength"})

    def test_logged_in_write_without_token_is_403(self):
        client = csrf_client(UserFactory())
        response = client.post("/api/v1/exercises", data=self.body, content_type="application/json")
        assert response.status_code == 403

    def test_logged_in_write_with_token_succeeds(self):
        client = csrf_client(UserFactory())
        headers = with_token(client)
        response = client.post("/api/v1/exercises", data=self.body, content_type="application/json", **headers)
        assert response.status_code == 201

    def test_anonymous_write_without_token_is_403_before_401(self):
        response = csrf_client().post("/api/v1/exercises", data=self.body, content_type="application/json")
        assert response.status_code == 403

    def test_anonymous_write_with_token_is_401(self):
        client = csrf_client()
        headers = with_token(client)
        response = client.post("/api/v1/exercises", data=self.body, content_type="application/json", **headers)
        assert response.status_code == 401

    def test_anonymous_read_is_401(self):
        assert csrf_client().get("/api/v1/exercises").status_code == 401
