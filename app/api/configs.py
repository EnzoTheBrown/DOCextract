from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_project
from app.db.models import ConfigStatus, ExtractionConfig, Project, User
from app.db.session import get_session
from app.schemas.configs import ConfigCreate, ConfigRead, ConfigUpdate, PublishResponse

router = APIRouter(tags=["configs"])


@router.post("/projects/{project_id}/configs", response_model=ConfigRead)
async def create_config(
    payload: ConfigCreate,
    project: Project = Depends(get_project),
    session: AsyncSession = Depends(get_session),
) -> ConfigRead:
    config = ExtractionConfig(
        project_id=project.id,
        name=payload.name,
        instructions_prompt=payload.instructions_prompt,
        output_schema_json=payload.output_schema_json,
        model_settings_json=payload.model_settings_json,
        ocr_settings_json=payload.ocr_settings_json,
    )
    session.add(config)
    await session.commit()
    await session.refresh(config)
    return config


@router.get("/projects/{project_id}/configs", response_model=list[ConfigRead])
async def list_configs(
    project: Project = Depends(get_project),
    session: AsyncSession = Depends(get_session),
) -> list[ConfigRead]:
    result = await session.execute(select(ExtractionConfig).where(ExtractionConfig.project_id == project.id))
    return list(result.scalars().all())


@router.get("/configs/{config_id}", response_model=ConfigRead)
async def get_config(
    config_id: str,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> ConfigRead:
    try:
        config_uuid = uuid.UUID(config_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Config not found") from exc
    result = await session.execute(
        select(ExtractionConfig)
        .join(Project)
        .where(ExtractionConfig.id == config_uuid, Project.owner_user_id == current_user.id)
    )
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Config not found")
    return config


@router.patch("/configs/{config_id}", response_model=ConfigRead)
async def update_config(
    config_id: str,
    payload: ConfigUpdate,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> ConfigRead:
    try:
        config_uuid = uuid.UUID(config_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Config not found") from exc
    result = await session.execute(
        select(ExtractionConfig)
        .join(Project)
        .where(ExtractionConfig.id == config_uuid, Project.owner_user_id == current_user.id)
    )
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Config not found")
    if config.status != ConfigStatus.draft:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only draft configs can be updated")

    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(config, key, value)

    session.add(config)
    await session.commit()
    await session.refresh(config)
    return config


@router.post("/configs/{config_id}/publish", response_model=PublishResponse)
async def publish_config(
    config_id: str,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> PublishResponse:
    try:
        config_uuid = uuid.UUID(config_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Config not found") from exc
    result = await session.execute(
        select(ExtractionConfig)
        .join(Project)
        .where(ExtractionConfig.id == config_uuid, Project.owner_user_id == current_user.id)
    )
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Config not found")

    config.status = ConfigStatus.published
    config.published_version = config.published_version + 1 if config.published_version else 1
    config.published_at = datetime.now(timezone.utc)

    session.add(config)
    await session.commit()
    await session.refresh(config)

    return PublishResponse(endpoint_url=f"/v1/extract/{config.id}", published_version=config.published_version)
