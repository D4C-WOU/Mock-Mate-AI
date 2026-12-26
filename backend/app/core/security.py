from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from pwdlib import PasswordHash

from app.core.config import settings
from app.core.exceptions import AuthenticationError

_password_hash = PasswordHash.recommended()
# Precomputed dummy hash used when a login email does not exist to keep timing closer.
_DUMMY_PASSWORD_HASH = _password_hash.hash("mockmate-timing-pad-do-not-use")

ACCESS_TOKEN_TYPE = "access"


def normalize_email(email: str) -> str:
    """Canonicalize an email address for lookup and storage."""
    return email.strip().lower()


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2 via pwdlib."""
    return _password_hash.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against its stored Argon2 hash."""
    return _password_hash.verify(plain_password, password_hash)


def verify_dummy_password(plain_password: str) -> None:
    """Run a password hash verification when the target user record is missing."""
    _password_hash.verify(plain_password, _DUMMY_PASSWORD_HASH)


def create_access_token(
    subject: uuid.UUID | str,
    *,
    expires_delta: timedelta | None = None,
    extra_claims: dict[str, Any] | None = None,
) -> tuple[str, int]:
    """Create a signed JWT access token and return ``(token, expires_in_seconds)``."""
    now = datetime.now(UTC)
    delta = (
        expires_delta
        if expires_delta is not None
        else timedelta(minutes=settings.access_token_expire_minutes)
    )
    expires_at = now + delta

    payload: dict[str, Any] = {
        "sub": str(subject),
        "type": ACCESS_TOKEN_TYPE,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
        "jti": str(uuid.uuid4()),
    }
    if extra_claims:
        payload.update(extra_claims)

    token = jwt.encode(
        payload,
        settings.get_jwt_secret_key(),
        algorithm=settings.jwt_algorithm,
    )
    return token, max(int(delta.total_seconds()), 0)


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a signed JWT access token."""
    try:
        payload = jwt.decode(
            token,
            settings.get_jwt_secret_key(),
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "exp", "iat", "type"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise AuthenticationError("Access token has expired.", code="token_expired") from exc
    except jwt.InvalidTokenError as exc:
        raise AuthenticationError("Invalid access token.", code="invalid_token") from exc

    if payload.get("type") != ACCESS_TOKEN_TYPE:
        raise AuthenticationError("Invalid token type.", code="invalid_token_type")

    return payload
