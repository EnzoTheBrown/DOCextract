from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_project_by_api_key
from app.db.models import (
    ConfigStatus,
    ExtractionConfig,
    ExtractionRun,
    Project,
    RunStatus,
    RunType,
    StoredDocument,
)
from app.db.session import get_session
from app.schemas.extract import ExtractResponse, PreviewResponse
from app.services.docling_service import parse_document
from app.services.extraction_service import run_extraction
from app.services.storage_service import StorageService

router = APIRouter(tags=["extraction"])

ALLOWED_MIME = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "image/png",
    "image/jpeg",
    "image/tiff",
    "text/plain",
}

def _parse_json_field(value: str | None, field_name: str) -> dict | None:
    if value is None:
        return None
    try:
        return json.loads(value)
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid JSON for {field_name}",
        ) from exc


@router.post("/configs/{config_id}/preview", response_model=PreviewResponse)
async def preview_extract(
    config_id: str,
    file: UploadFile = File(...),
    instructions_prompt: str | None = Form(default=None),
    output_schema_json: str | None = Form(default=None),
    model_settings_json: str | None = Form(default=None),
    ocr_settings_json: str | None = Form(default=None),
    session: AsyncSession = Depends(get_session),
    current_user=Depends(get_current_user),
) -> PreviewResponse:
    try:
        config_uuid = uuid.UUID(config_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Config not found") from exc
    if file.content_type not in ALLOWED_MIME:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported file type")

    result = await session.execute(
        select(ExtractionConfig)
        .join(Project)
        .where(ExtractionConfig.id == config_uuid, Project.owner_user_id == current_user.id)
    )
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Config not found")

    storage = StorageService()
    try:
        path, sha256, _ = await storage.save_upload(file)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    stored = StoredDocument(project_id=config.project_id, storage_path=path, sha256=sha256)
    session.add(stored)
    await session.flush()

    run = ExtractionRun(
        config_id=config.id,
        run_type=RunType.preview,
        input_filename=file.filename or "upload",
        input_mime=file.content_type or "application/octet-stream",
        status=RunStatus.processing,
    )
    session.add(run)
    await session.flush()

    try:
        effective_prompt = instructions_prompt or config.instructions_prompt
        effective_schema = config.output_schema_json
        parsed_schema = _parse_json_field(output_schema_json, "output_schema_json")
        if parsed_schema is not None:
            effective_schema = parsed_schema
        effective_model_settings = config.model_settings_json
        parsed_model_settings = _parse_json_field(model_settings_json, "model_settings_json")
        if parsed_model_settings is not None:
            effective_model_settings = parsed_model_settings
        effective_ocr_settings = config.ocr_settings_json
        parsed_ocr_settings = _parse_json_field(ocr_settings_json, "ocr_settings_json")
        if parsed_ocr_settings is not None:
            effective_ocr_settings = parsed_ocr_settings

        doc_text, artifacts = parse_document(path, file.content_type, effective_ocr_settings)
        extraction = await run_extraction(
            instructions_prompt=effective_prompt,
            output_schema=effective_schema,
            document_text=doc_text,
            model_settings=effective_model_settings,
        )

        run.docling_text = doc_text
        run.docling_artifacts_json = artifacts
        run.extracted_json = extraction.extracted_json
        run.llm_raw_response = extraction.raw_response
        run.status = RunStatus.succeeded
        run.metrics_json = extraction.usage or {}
        run.finished_at = datetime.now(timezone.utc)
    except Exception as exc:
        run.status = RunStatus.failed
        run.error_message = str(exc)
        run.finished_at = datetime.now(timezone.utc)
    finally:
        session.add(run)
        await session.commit()
        await session.refresh(run)

    if run.status == RunStatus.failed:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=run.error_message or "Extraction failed")

    evidence = None
    if run.docling_artifacts_json and run.docling_artifacts_json.get("pages"):
        evidence = run.docling_artifacts_json.get("pages")[:5]

    return PreviewResponse(run_id=run.id, extracted_json=run.extracted_json, evidence=evidence)


@router.post("/v1/extract/{config_id}", response_model=ExtractResponse)
async def public_extract(
    config_id: str,
    file: UploadFile = File(...),
    session: AsyncSession = Depends(get_session),
    project: Project = Depends(get_project_by_api_key),
) -> ExtractResponse:
    try:
        config_uuid = uuid.UUID(config_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Config not found") from exc
    if file.content_type not in ALLOWED_MIME:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported file type")

    result = await session.execute(
        select(ExtractionConfig).where(
            ExtractionConfig.id == config_uuid,
            ExtractionConfig.project_id == project.id,
            ExtractionConfig.status == ConfigStatus.published,
        )
    )
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Config not published")

    storage = StorageService()
    try:
        path, sha256, _ = await storage.save_upload(file)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    stored = StoredDocument(project_id=config.project_id, storage_path=path, sha256=sha256)
    session.add(stored)
    await session.flush()

    run = ExtractionRun(
        config_id=config.id,
        run_type=RunType.api,
        input_filename=file.filename or "upload",
        input_mime=file.content_type or "application/octet-stream",
        status=RunStatus.processing,
    )
    session.add(run)
    await session.flush()

    try:
        doc_text, artifacts = parse_document(path, file.content_type, config.ocr_settings_json)
        extraction = await run_extraction(
            instructions_prompt=config.instructions_prompt,
            output_schema=config.output_schema_json,
            document_text=doc_text,
            model_settings=config.model_settings_json,
        )

        run.docling_text = doc_text
        run.docling_artifacts_json = artifacts
        run.extracted_json = extraction.extracted_json
        run.llm_raw_response = extraction.raw_response
        run.status = RunStatus.succeeded
        run.metrics_json = extraction.usage or {}
        run.finished_at = datetime.now(timezone.utc)
    except Exception as exc:
        run.status = RunStatus.failed
        run.error_message = str(exc)
        run.finished_at = datetime.now(timezone.utc)
    finally:
        session.add(run)
        await session.commit()
        await session.refresh(run)

    if run.status == RunStatus.failed:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=run.error_message or "Extraction failed")

    return ExtractResponse(run_id=run.id, extracted_json=run.extracted_json, metadata={"status": run.status})
