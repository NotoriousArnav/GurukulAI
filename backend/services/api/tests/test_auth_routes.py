"""Route-level tests for the REST auth endpoints (register / login / me).

These run against a real async SQLAlchemy session backed by a throwaway SQLite
file (see conftest.py), so the whole auth path is exercised: password hashing,
JWT issuing, and bearer-token resolution.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

API_PREFIX = "/api"


class TestRegister:
    def test_register_returns_created_user(self, client: TestClient, registered_user):
        response = client.post(f"{API_PREFIX}/auth/register", json=registered_user)

        assert response.status_code == 201
        body = response.json()
        assert body["email"] == "student@example.com"
        assert body["id"] > 0
        assert "hashed_password" not in body
        assert "password" not in body

    def test_email_is_lowercased(self, client: TestClient):
        response = client.post(
            f"{API_PREFIX}/auth/register",
            json={"email": "MiXeD@Example.COM", "password": "password123"},
        )
        assert response.status_code == 201
        assert response.json()["email"] == "mixed@example.com"

    def test_duplicate_email_is_rejected(self, client: TestClient, registered_user):
        client.post(f"{API_PREFIX}/auth/register", json=registered_user)
        response = client.post(f"{API_PREFIX}/auth/register", json=registered_user)

        assert response.status_code == 400
        assert response.json()["detail"] == "Email already registered"

    def test_short_password_is_rejected(self, client: TestClient):
        response = client.post(
            f"{API_PREFIX}/auth/register",
            json={"email": "short@example.com", "password": "short"},
        )
        assert response.status_code == 422

    def test_invalid_email_is_rejected(self, client: TestClient):
        response = client.post(
            f"{API_PREFIX}/auth/register",
            json={"email": "not-an-email", "password": "password123"},
        )
        assert response.status_code == 422


class TestLogin:
    def test_valid_credentials_return_a_token(self, client: TestClient, registered_user):
        client.post(f"{API_PREFIX}/auth/register", json=registered_user)
        response = client.post(
            f"{API_PREFIX}/auth/login",
            data={
                "username": registered_user["email"],
                "password": registered_user["password"],
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["token_type"] == "bearer"
        assert body["access_token"].count(".") == 2  # JWT has three segments

    def test_login_is_case_insensitive_on_email(self, client: TestClient, registered_user):
        client.post(f"{API_PREFIX}/auth/register", json=registered_user)
        response = client.post(
            f"{API_PREFIX}/auth/login",
            data={"username": "STUDENT@EXAMPLE.COM", "password": registered_user["password"]},
        )
        assert response.status_code == 200

    def test_wrong_password_is_rejected(self, client: TestClient, registered_user):
        client.post(f"{API_PREFIX}/auth/register", json=registered_user)
        response = client.post(
            f"{API_PREFIX}/auth/login",
            data={"username": registered_user["email"], "password": "wrong-password"},
        )

        assert response.status_code == 401
        assert response.json()["detail"] == "Incorrect email or password"

    def test_unknown_email_is_rejected(self, client: TestClient):
        response = client.post(
            f"{API_PREFIX}/auth/login",
            data={"username": "ghost@example.com", "password": "password123"},
        )
        assert response.status_code == 401


class TestCurrentUser:
    def test_me_returns_the_authenticated_user(self, client: TestClient, auth_token, registered_user):
        response = client.get(
            f"{API_PREFIX}/auth/me",
            headers={"Authorization": f"Bearer {auth_token}"},
        )

        assert response.status_code == 200
        assert response.json()["email"] == registered_user["email"]

    def test_me_without_token_is_rejected(self, client: TestClient):
        response = client.get(f"{API_PREFIX}/auth/me")
        assert response.status_code == 401

    def test_me_with_garbage_token_is_rejected(self, client: TestClient):
        response = client.get(
            f"{API_PREFIX}/auth/me",
            headers={"Authorization": "Bearer not-a-real-token"},
        )
        assert response.status_code == 401
