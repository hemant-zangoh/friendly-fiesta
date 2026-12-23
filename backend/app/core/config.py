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

DEVELOPMENT = "development"
PRODUCTION = "production"
_KNOWN_ENVIRONMENTS = (DEVELOPMENT, PRODUCTION)
_TRUTHY_VALUES = ("1", "true", "yes", "on")


@dataclass(frozen=True)
class Settings:
    environment: str
    debug: bool
    provider_integrations_enabled: bool
    secret_key: Optional[str] = field(default=None, repr=False)

    @property
    def is_production(self) -> bool:
        return self.environment == PRODUCTION

    @classmethod
    def from_environ(cls, environ: Optional[Mapping[str, str]] = None) -> "Settings":
        source = os.environ if environ is None else environ
        environment = source.get("ENVIRONMENT", DEVELOPMENT).strip().lower() or DEVELOPMENT
        if environment not in _KNOWN_ENVIRONMENTS:
            raise ValueError(f"ENVIRONMENT must be one of {_KNOWN_ENVIRONMENTS}")
        providers_enabled = source.get("PROVIDER_INTEGRATIONS_ENABLED", "").strip().lower() in _TRUTHY_VALUES
        secret_key = (source.get("SECRET_KEY") or "").strip() or None
        if environment == PRODUCTION:
            return cls(
                environment=environment,
                debug=False,
                provider_integrations_enabled=False,
                secret_key=secret_key,
            )
        return cls(
            environment=environment,
            debug=True,
            provider_integrations_enabled=providers_enabled,
            secret_key=secret_key or "development-only-insecure-secret",
        )
