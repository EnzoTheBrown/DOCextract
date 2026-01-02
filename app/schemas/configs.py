from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.db.models import ConfigStatus


class ConfigCreate(BaseModel):
    name: str
    instructions_prompt: str
    output_schema_json: dict
    model_settings_json: dict = Field(default_factory=dict)
    ocr_settings_json: dict = Field(default_factory=dict)


class ConfigUpdate(BaseModel):
    name: str | None = None
    instructions_prompt: str | None = None
    output_schema_json: dict | None = None
    model_settings_json: dict | None = None
    ocr_settings_json: dict | None = None


class ConfigRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    name: str
    instructions_prompt: str
    output_schema_json: dict
    model_settings_json: dict
    ocr_settings_json: dict
    created_at: datetime
    updated_at: datetime
    status: ConfigStatus
    published_version: int
    published_at: datetime | None


class PublishResponse(BaseModel):
    endpoint_url: str
    published_version: int
