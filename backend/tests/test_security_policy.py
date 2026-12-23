"""Security policy checks for CAST-31: safe defaults, ownership of the
production boundary, and the provider-integration approval block.

These tests cover the configuration contract in backend/app/core/config.py.
They intentionally use no third-party libraries beyond pytest.
"""

import pytest

from backend.app.core.config import (
    DEVELOPMENT,
    PRODUCTION,
    Settings,
)


class TestSafeDefaults:
    def test_default_environment_is_development(self):
        settings = Settings.from_environ({})
        assert settings.environment == DEVELOPMENT
        assert not settings.is_production

    def test_development_allows_debug(self):
        settings = Settings.from_environ({})
        assert settings.debug is True

    def test_development_providers_disabled_by_default(self):
        settings = Settings.from_environ({})
        assert settings.provider_integrations_enabled is False

    def test_development_providers_enabled_only_when_requested(self):
        settings = Settings.from_environ({"PROVIDER_INTEGRATIONS_ENABLED": "true"})
        assert settings.provider_integrations_enabled is True

    def test_unknown_environment_is_rejected(self):
        with pytest.raises(ValueError):
            Settings.from_environ({"ENVIRONMENT": "staging"})

    def test_environment_is_normalized(self):
        settings = Settings.from_environ({"ENVIRONMENT": "  PRODUCTION  "})
        assert settings.environment == PRODUCTION
        assert settings.is_production


class TestProductionBoundary:
    def test_production_disables_debug(self):
        settings = Settings.from_environ({"ENVIRONMENT": PRODUCTION})
        assert settings.debug is False

    def test_production_blocks_provider_integrations_even_when_requested(self):
        settings = Settings.from_environ(
            {"ENVIRONMENT": PRODUCTION, "PROVIDER_INTEGRATIONS_ENABLED": "yes"}
        )
        assert settings.provider_integrations_enabled is False

    def test_production_has_no_default_secret(self):
        settings = Settings.from_environ({"ENVIRONMENT": PRODUCTION})
        assert settings.secret_key is None

    def test_production_reads_secret_from_environment_only(self):
        settings = Settings.from_environ(
            {"ENVIRONMENT": PRODUCTION, "SECRET_KEY": "test-value"}
        )
        assert settings.secret_key == "test-value"

    def test_production_treats_blank_secret_as_missing(self):
        settings = Settings.from_environ(
            {"ENVIRONMENT": PRODUCTION, "SECRET_KEY": "   "}
        )
        assert settings.secret_key is None


class TestSecretHandling:
    def test_secret_is_never_exposed_in_repr(self):
        settings = Settings.from_environ(
            {"ENVIRONMENT": PRODUCTION, "SECRET_KEY": "super-secret-value"}
        )
        assert "super-secret-value" not in repr(settings)
        assert "secret_key" not in repr(settings)

    def test_settings_are_immutable(self):
        settings = Settings.from_environ({})
        with pytest.raises(Exception):
            settings.environment = "production"  # type: ignore[misc]
