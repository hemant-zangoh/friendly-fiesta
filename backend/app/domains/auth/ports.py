"""Injectable delivery boundaries owned by the auth domain (CAST-24)."""

from __future__ import annotations

from typing import Protocol


class MailDeliveryError(RuntimeError):
    """Raised when a configured mail provider cannot accept a message."""


class MailPort(Protocol):
    def send_verification(self, email: str, token: str) -> None:
        """Deliver an account-verification message without logging its token."""

    def send_password_recovery(self, email: str, token: str) -> None:
        """Deliver a recovery message without logging its token."""
