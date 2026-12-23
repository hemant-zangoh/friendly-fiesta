"""Interview OS core configuration boundary (CAST-31).

Separates production configuration from development flags. Production
defaults are safe: debug is disabled, provider integrations stay disabled
until retention, roles, and data access are approved, and secrets come
only from the environment and are never exposed in representations.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Mapping, Optional
from urllib.parse import urlsplit

DEVELOPMENT = "development"
PRODUCTION = "production"
_KNOWN_ENVIRONMENTS = (DEVELOPMENT, PRODUCTION)
_TRUTHY_VALUES = ("1", "true", "yes", "on")
_FALSY_VALUES = ("0", "false", "no", "off")


@dataclass(frozen=True)
class Settings:
    environment: str
    debug: bool
    provider_integrations_enabled: bool
    secret_key: Optional[str] = field(default=None, repr=False)
    auth_trusted_origin: Optional[str] = None
    auth_cookie_secure: bool = False
    auth_allow_fixture_identity: bool = False

    @property
    def is_production(self) -> bool:
        return self.environment == PRODUCTION

    @classmethod
    def from_environ(cls, environ: Optional[Mapping[str, str]] = None) -> "Settings":
        source = os.environ if environ is None else environ
        environment = source.get("ENVIRONMENT", DEVELOPMENT).strip().lower() or DEVELOPMENT
        if environment not in _KNOWN_ENVIRONMENTS:
            raise ValueError(f"ENVIRONMENT must be one of {_KNOWN_ENVIRONMENTS}")
        providers_enabled = _boolean(
            source.get("PROVIDER_INTEGRATIONS_ENABLED"),
            default=False,
        )
        secret_key = (source.get("SECRET_KEY") or "").strip() or None
        trusted_origin = _normalized_origin(source.get("AUTH_TRUSTED_ORIGIN"))
        cookie_secure = _boolean(
            source.get("AUTH_COOKIE_SECURE"),
            default=environment == PRODUCTION,
        )
        fixture_identity = _boolean(
            source.get("AUTH_ALLOW_FIXTURE_IDENTITY"),
            default=False,
        )
        if environment == PRODUCTION:
            return cls(
                environment=environment,
                debug=False,
                provider_integrations_enabled=False,
                secret_key=secret_key,
                auth_trusted_origin=trusted_origin,
                auth_cookie_secure=True,
                auth_allow_fixture_identity=False,
            )
        return cls(
            environment=environment,
            debug=True,
            provider_integrations_enabled=providers_enabled,
            secret_key=secret_key or "development-only-insecure-secret",
            auth_trusted_origin=trusted_origin,
            auth_cookie_secure=cookie_secure,
            auth_allow_fixture_identity=fixture_identity,
        )


def _boolean(value: Optional[str], *, default: bool) -> bool:
    normalized = (value or "").strip().lower()
    if not normalized:
        return default
    if normalized in _TRUTHY_VALUES:
        return True
    if normalized in _FALSY_VALUES:
        return False
    raise ValueError("Boolean settings must be true or false")


def _normalized_origin(value: Optional[str]) -> Optional[str]:
    origin = (value or "").strip().rstrip("/")
    if not origin:
        return None
    parts = urlsplit(origin)
    if (
        parts.scheme not in ("http", "https")
        or not parts.netloc
        or parts.path
        or parts.query
        or parts.fragment
    ):
        raise ValueError("AUTH_TRUSTED_ORIGIN must be an absolute HTTP origin")
    return origin
