from __future__ import annotations

import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AuthenticationError, ConflictError
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    normalize_email,
    verify_dummy_password,
    verify_password,
)
from app.models.candidate_profile import CandidateProfile
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.auth import LoginRequest, RegisterRequest
from app.schemas.user import UpdateCandidateProfileRequest


class AuthService:
    """Authentication and owner-scoped user profile business logic."""

    def __init__(self, user_repository: UserRepository | None = None) -> None:
        self.user_repository = user_repository or UserRepository()

    async def register_user(
        self,
        session: AsyncSession,
        payload: RegisterRequest,
    ) -> tuple[User, str, int]:
        email = normalize_email(str(payload.email))
        existing = await self.user_repository.get_by_email(session, email)
        if existing is not None:
            raise ConflictError(
                "An account with this email already exists.",
                code="email_already_registered",
            )

        password_hash = hash_password(payload.password)
        try:
            user = await self.user_repository.create_user_with_profile(
                session,
                email=email,
                password_hash=password_hash,
                full_name=payload.full_name,
            )
            await session.commit()
        except IntegrityError as exc:
            await session.rollback()
            raise ConflictError(
                "An account with this email already exists.",
                code="email_already_registered",
            ) from exc

        token, expires_in = create_access_token(user.id)
        return user, token, expires_in

    async def authenticate_user(
        self,
        session: AsyncSession,
        payload: LoginRequest,
    ) -> tuple[User, str, int]:
        email = normalize_email(str(payload.email))
        user = await self.user_repository.get_by_email(session, email, with_profile=True)
        if user is None:
            verify_dummy_password(payload.password)
            raise AuthenticationError("Invalid email or password.", code="invalid_credentials")

        if not verify_password(payload.password, user.password_hash):
            raise AuthenticationError("Invalid email or password.", code="invalid_credentials")

        if not user.is_active:
            raise AuthenticationError("User account is inactive.", code="inactive_user")

        token, expires_in = create_access_token(user.id)
        return user, token, expires_in

    async def get_authenticated_user(
        self,
        session: AsyncSession,
        token: str,
    ) -> User:
        payload = decode_access_token(token)
        raw_sub = payload.get("sub")
        try:
            user_id = uuid.UUID(str(raw_sub))
        except (TypeError, ValueError) as exc:
            raise AuthenticationError(
                "Invalid access token subject.",
                code="invalid_token_subject",
            ) from exc

        user = await self.user_repository.get_by_id(session, user_id, with_profile=True)
        if user is None:
            raise AuthenticationError("User no longer exists.", code="user_not_found")
        if not user.is_active:
            raise AuthenticationError("User account is inactive.", code="inactive_user")
        return user

    async def update_own_profile(
        self,
        session: AsyncSession,
        user: User,
        payload: UpdateCandidateProfileRequest,
    ) -> CandidateProfile:
        updates = payload.model_dump(exclude_unset=True)
        if "full_name" in updates and updates["full_name"] is not None:
            updates["full_name"] = updates["full_name"].strip()

        profile = user.candidate_profile
        if profile is None:
            profile = await self.user_repository.create_profile_for_user(
                session,
                user=user,
                full_name=str(updates.pop("full_name", None) or user.email.split("@")[0]),
            )

        if updates:
            profile = await self.user_repository.update_candidate_profile(
                session,
                profile,
                fields=updates,
            )

        await session.commit()
        return profile
