"""Phase 1 deliverable: the configured database is reachable and correctly shaped."""

from __future__ import annotations

import pytest

from app.core.config import Settings
from app.database.engine import check_database_connection
from migrations import runner


def _settings(url: str) -> Settings:
    return Settings(app_env="test", database_url=url, _env_file=None)


@pytest.mark.db
def test_connection_reports_server_and_schema(admin_url: str, migrated: str) -> None:
    result = check_database_connection(_settings(admin_url))

    assert result["server_version"].startswith("16."), result["server_version"]
    assert result["migrations_applied"] == len(runner.discover())
    assert result["public_tables"] >= 50
    assert result["rls_helpers_present"] is True


def test_default_environment_is_production() -> None:
    # Fail-closed: a missing APP_ENV must never enable development behaviour.
    assert Settings.model_fields["app_env"].default == "production"


def test_missing_database_url_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "")
    with pytest.raises(ValueError, match="DATABASE_URL"):
        Settings(app_env="test", _env_file=None)
