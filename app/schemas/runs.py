from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.db.models import RunStatus, RunType


class RunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    config_id: UUID
    run_type: RunType
    input_filename: str
    input_mime: str
    docling_text: str | None
    docling_artifacts_json: dict | None
    llm_raw_response: str | None
    extracted_json: dict | None
    status: RunStatus
    error_message: str | None
    created_at: datetime
    finished_at: datetime | None
    metrics_json: dict
