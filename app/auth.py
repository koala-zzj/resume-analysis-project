"""Invite-code access control for the hosted real-analysis mode.

Codes are bearer secrets in ``ACCESS_CODES``. Only a short hash is persisted
as the run owner, so the database never contains the code itself.
"""

from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass

from .config import Settings


@dataclass(frozen=True, slots=True)
class AccessContext:
    owner: str
    remaining: int


def owner_for(code: str) -> str:
    """Stable, non-reversible owner id for a code (never persist the code)."""
    return hashlib.sha256(f"jobfit:{code}".encode("utf-8")).hexdigest()[:20]


def is_valid(settings: Settings, code: str) -> bool:
    return any(
        hmac.compare_digest(code, candidate) for candidate in settings.access_codes
    )