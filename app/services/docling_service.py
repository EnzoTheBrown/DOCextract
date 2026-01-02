from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


def _fallback_text(file_path: str) -> str:
    path = Path(file_path)
    if path.suffix.lower() in {".txt", ".md"}:
        return path.read_text(encoding="utf-8", errors="ignore")
    return ""


def parse_document(file_path: str, mime: str | None, ocr_settings: dict | None = None) -> tuple[str, dict]:
    """
    Best-effort Docling wrapper. Uses DocumentConverter if available, with a fallback
    for plain text files. Returns plain text plus lightweight artifacts.
    """
    ocr_settings = ocr_settings or {}
    try:
        from docling.document_converter import DocumentConverter
    except Exception as exc:  # pragma: no cover - optional import
        logger.warning("Docling import failed: %s", exc)
        return _fallback_text(file_path), {"note": "docling_unavailable"}

    try:
        converter = DocumentConverter(
            force_ocr=ocr_settings.get("force_ocr", False),
            ocr_lang=ocr_settings.get("language"),
        )
        result = converter.convert(file_path)
        document = result.document

        text = ""
        if hasattr(document, "export_to_markdown"):
            text = document.export_to_markdown()
        elif hasattr(document, "text"):
            text = document.text
        else:
            text = str(document)

        artifacts: dict[str, Any] = {}
        if hasattr(document, "pages"):
            pages = []
            for page in document.pages:
                page_text = getattr(page, "text", "")
                pages.append({"page_number": getattr(page, "number", None), "text": page_text})
            artifacts["pages"] = pages

        return text, artifacts
    except Exception as exc:  # pragma: no cover - docling can raise many errors
        logger.exception("Docling parse failed: %s", exc)
        return _fallback_text(file_path), {"note": "docling_failed", "error": str(exc)}
