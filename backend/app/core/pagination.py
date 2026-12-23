"""Bounded cursor pagination helpers for the Interview OS API (CAST-22).

Cursors are opaque base64url tokens carrying the last seen row identifier,
so pagination stays stable while rows are added or removed. Page sizes are
clamped to a bounded range; callers can never request unbounded pages.
"""

from __future__ import annotations

import base64
import binascii
import json
from typing import Iterable, Optional

from backend.app.core.errors import INVALID_CURSOR, ApiError

DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100


def clamp_limit(limit: int) -> int:
    """Clamp a requested page size into the bounded [1, MAX_PAGE_SIZE]."""
    return max(1, min(int(limit), MAX_PAGE_SIZE))


def encode_cursor(last_id: str) -> str:
    """Encode the last row identifier as an opaque pagination cursor."""
    payload = json.dumps({"id": str(last_id)}).encode("utf-8")
    return base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")


def decode_cursor(cursor: str) -> str:
    """Decode a cursor into the last row identifier or raise ApiError 400."""
    try:
        padding = "=" * (-len(cursor) % 4)
        payload = base64.urlsafe_b64decode(cursor + padding)
        decoded = json.loads(payload)
        last_id = decoded["id"]
    except (binascii.Error, ValueError, TypeError, KeyError):
        raise ApiError(400, INVALID_CURSOR, "Invalid pagination cursor.")
    if not isinstance(last_id, str) or not last_id:
        raise ApiError(400, INVALID_CURSOR, "Invalid pagination cursor.")
    return last_id


def paginate(
    rows: Iterable[str],
    limit: int,
    cursor: Optional[str] = None,
) -> dict:
    """Return a bounded page over ascending row identifiers.

    Rows are opaque identifiers compared lexicographically, which matches
    the stable ordering contract in docs/api/conventions.md.
    """
    page_size = clamp_limit(limit)
    ordered = sorted(rows)
    if cursor is not None:
        after = decode_cursor(cursor)
        ordered = [row_id for row_id in ordered if row_id > after]
    page = ordered[:page_size]
    next_cursor = encode_cursor(page[-1]) if len(ordered) > page_size else None
    return {
        "items": page,
        "limit": page_size,
        "next_cursor": next_cursor,
    }
