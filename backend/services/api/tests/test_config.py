"""Unit tests for app.core.config.Settings."""

from __future__ import annotations

import pytest

from app.core.config import Settings


def make_settings(**overrides) -> Settings:
    """Build Settings from explicit values only (no .env, no real environment)."""
    base = {
        "_env_file": None,
        "database_url": None,
        "cors_origins": "http://localhost:5173",
    }
    base.update(overrides)
    return Settings(**base)


class TestApiPrefix:
    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("/api", "/api"),
            ("api", "/api"),
            ("/api/", "/api"),
            ("api/v1", "/api/v1"),
        ],
    )
    def test_prefix_is_normalised(self, raw, expected):
        assert make_settings(api_prefix=raw).api_prefix == expected


class TestCorsOrigins:
    def test_single_origin(self):
        assert make_settings(cors_origins="http://localhost:5173").cors_origins_list == [
            "http://localhost:5173"
        ]

    def test_comma_separated_origins_are_split_and_stripped(self):
        settings = make_settings(cors_origins="http://a.com, http://b.com ,http://c.com")
        assert settings.cors_origins_list == ["http://a.com", "http://b.com", "http://c.com"]

    def test_blank_entries_are_dropped(self):
        assert make_settings(cors_origins="http://a.com,,").cors_origins_list == ["http://a.com"]


class TestDatabaseUrl:
    def test_built_from_parts_when_no_override(self):
        settings = make_settings(
            database_url=None,
            postgres_user="u",
            postgres_password="p",
            postgres_host="db",
            postgres_port=5433,
            postgres_db="app",
        )
        assert settings.sqlalchemy_database_url == "postgresql+asyncpg://u:p@db:5433/app"

    def test_explicit_url_wins_over_parts(self):
        settings = make_settings(database_url="postgresql+asyncpg://x:y@z:5432/w")
        assert settings.sqlalchemy_database_url == "postgresql+asyncpg://x:y@z:5432/w"


class TestDefaults:
    def test_access_token_expiry_default_is_one_hour(self):
        assert make_settings().access_token_expire_minutes == 60

    def test_jwt_secret_has_a_minimum_length(self):
        with pytest.raises(ValueError):
            make_settings(jwt_secret_key="short")
