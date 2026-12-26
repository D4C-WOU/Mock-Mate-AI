from __future__ import annotations

import uuid
from datetime import timedelta

import jwt
import pytest

from app.core.config import Settings, settings
from app.core.exceptions import AuthenticationError
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    normalize_email,
    verify_password,
)


def test_normalize_email() -> None:
    assert normalize_email("  Alice.Smith@Example.COM \n") == "alice.smith@example.com"


def test_password_hash_and_verify() -> None:
    plain = "StrongPassw0rd!"
    hashed = hash_password(plain)

    assert hashed != plain
    assert hashed.startswith("$argon2")
    assert verify_password(plain, hashed) is True
    assert verify_password("WrongPassw0rd!", hashed) is False


def test_create_and_decode_access_token() -> None:
    user_id = uuid.uuid4()
    token, expires_in = create_access_token(user_id)

    assert expires_in == settings.access_token_expire_minutes * 60
    payload = decode_access_token(token)
    assert payload["sub"] == str(user_id)
    assert payload["type"] == "access"
    assert "jti" in payload
    assert payload["exp"] > payload["iat"]


def test_expired_access_token_rejected() -> None:
    token, _ = create_access_token(uuid.uuid4(), expires_delta=timedelta(seconds=-5))
    with pytest.raises(AuthenticationError) as exc_info:
        decode_access_token(token)
    assert exc_info.value.code == "token_expired"


def test_tampered_access_token_rejected() -> None:
    token, _ = create_access_token(uuid.uuid4())
    tampered = f"{token[:-2]}aa"
    with pytest.raises(AuthenticationError) as exc_info:
        decode_access_token(tampered)
    assert exc_info.value.code == "invalid_token"


def test_wrong_token_type_rejected() -> None:
    payload = {
        "sub": str(uuid.uuid4()),
        "type": "refresh",
        "iat": 1_700_000_000,
        "exp": 4_102_444_800,
    }
    token = jwt.encode(payload, settings.get_jwt_secret_key(), algorithm=settings.jwt_algorithm)
    with pytest.raises(AuthenticationError) as exc_info:
        decode_access_token(token)
    assert exc_info.value.code == "invalid_token_type"


def test_production_requires_strong_jwt_secret() -> None:
    cfg = Settings(_env_file=None, app_env="production", jwt_secret_key="short-secret")
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        cfg.get_jwt_secret_key()

    strong_cfg = Settings(_env_file=None, app_env="production", jwt_secret_key="a" * 32)
    assert strong_cfg.get_jwt_secret_key() == "a" * 32
