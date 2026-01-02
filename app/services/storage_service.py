from __future__ import annotations

import hashlib
import os
import uuid
from pathlib import Path

from fastapi import UploadFile

from app.core.settings import get_settings


class StorageService:
    def __init__(self, base_dir: str | None = None) -> None:
        settings = get_settings()
        self.base_dir = Path(base_dir or settings.upload_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.max_bytes = settings.max_upload_mb * 1024 * 1024

    async def save_upload(self, upload: UploadFile) -> tuple[str, str, int]:
        file_id = uuid.uuid4().hex
        safe_name = upload.filename or "upload.bin"
        dest_path = self.base_dir / f"{file_id}_{safe_name}"

        total = 0
        digest = hashlib.sha256()

        with dest_path.open("wb") as buffer:
            while True:
                chunk = await upload.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > self.max_bytes:
                    buffer.close()
                    dest_path.unlink(missing_ok=True)
                    raise ValueError("File too large")
                digest.update(chunk)
                buffer.write(chunk)

        return str(dest_path), digest.hexdigest(), total

    def open(self, path: str):
        return open(path, "rb")

    def delete(self, path: str) -> None:
        if path and os.path.exists(path):
            os.remove(path)
