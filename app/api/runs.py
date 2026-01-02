from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user_optional, get_project_by_api_key_optional
from app.db.models import ExtractionConfig, ExtractionRun, Project, User
from app.db.session import get_session
from app.schemas.runs import RunRead

router = APIRouter(prefix="/runs", tags=["runs"])


@router.get("/{run_id}", response_model=RunRead)
async def get_run(
    run_id: str,
    session: AsyncSession = Depends(get_session),
    current_user: User | None = Depends(get_current_user_optional),
    project: Project | None = Depends(get_project_by_api_key_optional),
) -> RunRead:
    try:
        run_uuid = uuid.UUID(run_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found") from exc
    result = await session.execute(select(ExtractionRun).where(ExtractionRun.id == run_uuid))
    run = result.scalar_one_or_none()
    if not run:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found")

    if current_user:
        owner_result = await session.execute(
            select(Project)
            .join(ExtractionConfig)
            .where(Project.owner_user_id == current_user.id, ExtractionConfig.id == run.config_id)
        )
        if owner_result.scalar_one_or_none():
            return run
    if project:
        config_result = await session.execute(
            select(Project)
            .join(ExtractionConfig)
            .where(Project.id == project.id, ExtractionConfig.id == run.config_id)
        )
        if config_result.scalar_one_or_none():
            return run

    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to access this run")
