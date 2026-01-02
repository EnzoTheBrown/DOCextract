from __future__ import annotations

import time
from typing import Any

from pydantic import BaseModel, Field, create_model
from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIModel

from app.core.settings import get_settings


class ExtractionResult(BaseModel):
    extracted_json: dict | None
    raw_response: str | None
    usage: dict | None


def _build_model_from_schema(schema: dict, name: str = "DynamicSchema") -> type[BaseModel]:
    if schema.get("type") != "object" or "properties" not in schema:
        return create_model(name, value=(Any, ...))

    fields: dict[str, tuple[Any, Any]] = {}
    required = set(schema.get("required", []))

    for field_name, field_schema in schema.get("properties", {}).items():
        field_type = _schema_to_type(field_schema, f"{name}_{field_name}")
        default = ... if field_name in required else None
        fields[field_name] = (field_type, Field(default=default, description=field_schema.get("description")))

    return create_model(name, **fields)


def _schema_to_type(schema: dict, name: str) -> Any:
    schema_type = schema.get("type")
    if schema_type == "string":
        return str
    if schema_type == "number":
        return float
    if schema_type == "integer":
        return int
    if schema_type == "boolean":
        return bool
    if schema_type == "array":
        items = schema.get("items", {})
        return list[_schema_to_type(items, f"{name}_item")]
    if schema_type == "object":
        return _build_model_from_schema(schema, name)
    return Any


def _truncate_text(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    return text[:max_chars]


async def run_extraction(
    instructions_prompt: str,
    output_schema: dict,
    document_text: str,
    model_settings: dict | None = None,
) -> ExtractionResult:
    settings = get_settings()
    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY is not configured")
    model_settings = model_settings or {}

    model_name = model_settings.get("model", settings.openai_model)
    temperature = model_settings.get("temperature", 0.2)
    max_tokens = model_settings.get("max_tokens")

    response_model = _build_model_from_schema(output_schema)
    doc_text = _truncate_text(document_text, settings.max_doc_chars)

    system_prompt = (
        "You are a structured data extraction engine. "
        "Return only JSON matching the provided schema. "
        "If a field is missing, return null or an empty list as appropriate."
    )
    user_prompt = f"""
Instructions:
{instructions_prompt}

Document:
{doc_text}
"""

    model = OpenAIModel(model_name, api_key=settings.openai_api_key)
    agent = Agent(model=model, result_type=response_model, system_prompt=system_prompt)

    start = time.monotonic()
    run_kwargs: dict[str, Any] = {"temperature": temperature}
    if max_tokens is not None:
        run_kwargs["max_tokens"] = max_tokens

    result = await agent.run(user_prompt, **run_kwargs)
    latency = time.monotonic() - start

    data = result.data.model_dump() if hasattr(result.data, "model_dump") else result.data
    raw = getattr(result, "raw_response", None)
    usage = None
    if getattr(result, "usage", None):
        usage = result.usage.model_dump()
    usage = usage or {"latency_seconds": latency}

    return ExtractionResult(extracted_json=data, raw_response=raw, usage=usage)
