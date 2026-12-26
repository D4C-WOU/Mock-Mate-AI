from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.candidate_profile import CandidateProfile
from app.models.user import User


class UserRepository:
    """Async data-access methods for User and CandidateProfile records."""

    async def get_by_id(
        self,
        session: AsyncSession,
        user_id: uuid.UUID,
        *,
        with_profile: bool = False,
    ) -> User | None:
        stmt = select(User).where(User.id == user_id)
        if with_profile:
            stmt = stmt.options(selectinload(User.candidate_profile))
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_email(
        self,
        session: AsyncSession,
        email: str,
        *,
        with_profile: bool = False,
    ) -> User | None:
        stmt = select(User).where(User.email == email)
        if with_profile:
            stmt = stmt.options(selectinload(User.candidate_profile))
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def create_user_with_profile(
        self,
        session: AsyncSession,
        *,
        email: str,
        password_hash: str,
        full_name: str,
    ) -> User:
        user = User(
            email=email,
            password_hash=password_hash,
            is_active=True,
        )
        profile = CandidateProfile(
            user=user,
            full_name=full_name,
            extracted_data={},
        )
        session.add_all([user, profile])
        await session.flush()
        await session.refresh(user, attribute_names=["candidate_profile"])
        return user

    async def create_profile_for_user(
        self,
        session: AsyncSession,
        *,
        user: User,
        full_name: str,
    ) -> CandidateProfile:
        profile = CandidateProfile(
            user_id=user.id,
            full_name=full_name,
            extracted_data={},
        )
        session.add(profile)
        await session.flush()
        return profile

    async def update_candidate_profile(
        self,
        session: AsyncSession,
        profile: CandidateProfile,
        *,
        fields: dict[str, object],
    ) -> CandidateProfile:
        for key, value in fields.items():
            setattr(profile, key, value)
        await session.flush()
        await session.refresh(profile)
        return profile
