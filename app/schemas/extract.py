from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel


class PreviewResponse(BaseModel):
    run_id: UUID
    extracted_json: dict | None
    evidence: list[dict] | None = None


class ExtractResponse(BaseModel):
    run_id: UUID
    extracted_json: dict | None
    metadata: dict | None = None
