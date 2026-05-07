from __future__ import annotations

import os
import shutil
from pathlib import Path


UPLOAD_DIR = Path(os.environ.get("UPLOAD_DIR", "/tmp/agenticidp/uploads"))


def ensure_upload_dir() -> None:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def save_upload(file_bytes: bytes, filename: str) -> str:
    ensure_upload_dir()
    dest = UPLOAD_DIR / filename
    dest.write_bytes(file_bytes)
    return str(dest)


def read_file(file_path: str) -> bytes:
    return Path(file_path).read_bytes()


def delete_file(file_path: str) -> None:
    p = Path(file_path)
    if p.exists():
        p.unlink()
