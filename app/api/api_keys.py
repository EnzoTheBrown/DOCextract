from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_project
from app.core.security import api_key_prefix, generate_api_key, hash_api_key
from app.db.models import ApiKey, Project
from app.db.session import get_session
from app.schemas.api_keys import ApiKeyCreateResponse, ApiKeyRead

router = APIRouter(prefix="/projects/{project_id}/api-keys", tags=["api-keys"])


@router.post("", response_model=ApiKeyCreateResponse)
async def create_api_key(
    project: Project = Depends(get_project),
    session: AsyncSession = Depends(get_session),
) -> ApiKeyCreateResponse:
    secret = generate_api_key()
    api_key = ApiKey(
        project_id=project.id,
        prefix=api_key_prefix(secret),
        hashed_secret=hash_api_key(secret),
    )
    session.add(api_key)
    await session.commit()
    await session.refresh(api_key)

    return ApiKeyCreateResponse(
        id=api_key.id,
        prefix=api_key.prefix,
        key=secret,
        created_at=api_key.created_at,
    )


@router.get("", response_model=list[ApiKeyRead])
async def list_api_keys(
    project: Project = Depends(get_project),
    session: AsyncSession = Depends(get_session),
) -> list[ApiKeyRead]:
    result = await session.execute(select(ApiKey).where(ApiKey.project_id == project.id))
    return list(result.scalars().all())


@router.post("/{key_id}/revoke", response_model=ApiKeyRead)
async def revoke_api_key(
    key_id: str,
    project: Project = Depends(get_project),
    session: AsyncSession = Depends(get_session),
) -> ApiKeyRead:
    try:
        key_uuid = uuid.UUID(key_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="API key not found") from exc
    result = await session.execute(select(ApiKey).where(ApiKey.id == key_uuid, ApiKey.project_id == project.id))
    api_key = result.scalar_one_or_none()
    if not api_key:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="API key not found")
    if not api_key.revoked_at:
        api_key.revoked_at = datetime.now(timezone.utc)
        session.add(api_key)
        await session.commit()
        await session.refresh(api_key)
    return api_key
