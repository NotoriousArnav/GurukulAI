"""Unit tests for app.core.security (password hashing + JWT handling)."""

from __future__ import annotations

from datetime import timedelta

import pytest

from app.core.security import (
    create_access_token,
    decode_access_token,
    get_password_hash,
    verify_password,
)


class TestPasswordHashing:
    def test_hash_is_not_the_plaintext(self):
        hashed = get_password_hash("password123")
        assert hashed != "password123"
        assert hashed.startswith("$2")

    def test_correct_password_verifies(self):
        hashed = get_password_hash("password123")
        assert verify_password("password123", hashed) is True

    def test_wrong_password_is_rejected(self):
        hashed = get_password_hash("password123")
        assert verify_password("password124", hashed) is False

    def test_same_password_hashes_differently(self):
        """bcrypt salts every hash, so two hashes of one password must differ."""
        assert get_password_hash("password123") != get_password_hash("password123")


class TestAccessToken:
    def test_round_trip_preserves_claims(self):
        token = create_access_token(42, email="a@b.com", full_name="Test User")
        payload = decode_access_token(token)
        assert payload["sub"] == "42"
        assert payload["uid"] == 42
        assert payload["email"] == "a@b.com"
        assert payload["name"] == "Test User"
        assert payload["is_superuser"] is False
        assert payload["type"] == "access"

    def test_none_claims_are_omitted(self):
        payload = decode_access_token(create_access_token(1))
        assert "email" not in payload
        assert "name" not in payload

    def test_superuser_flag_is_carried(self):
        payload = decode_access_token(create_access_token(1, is_superuser=True))
        assert payload["is_superuser"] is True

    def test_expired_token_is_rejected(self):
        token = create_access_token(1, expires_delta=timedelta(seconds=-1))
        with pytest.raises(ValueError):
            decode_access_token(token)

    def test_tampered_token_is_rejected(self):
        token = create_access_token(1)
        header, payload, signature = token.split(".")
        tampered = ".".join([header, payload, signature[:-2] + "aa"])
        with pytest.raises(ValueError):
            decode_access_token(tampered)

    def test_garbage_token_is_rejected(self):
        with pytest.raises(ValueError):
            decode_access_token("not-a-jwt")

    def test_token_without_access_type_is_rejected(self, monkeypatch):
        """A token signed correctly but not marked as an access token must fail."""
        from jose import jwt

        from app.core.config import get_settings

        settings = get_settings()
        token = jwt.encode(
            {"sub": "1", "type": "refresh"},
            settings.jwt_secret_key,
            algorithm=settings.jwt_algorithm,
        )
        with pytest.raises(ValueError):
            decode_access_token(token)
