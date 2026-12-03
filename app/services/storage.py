"""Resume file storage with type/size/content validation."""

from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile

from app.core.config import settings

CONTENT_TYPES = {
    ".pdf": "application/pdf",
    ".doc": "application/msword",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
# First bytes of each format - stops people renaming an .exe to .pdf
MAGIC_BYTES = {
    ".pdf": b"%PDF",
    ".doc": b"\xd0\xcf\x11\xe0",
    ".docx": b"PK\x03\x04",
}
CHUNK = 1024 * 1024


def upload_dir() -> Path:
    path = Path(settings.UPLOAD_DIR)
    path.mkdir(parents=True, exist_ok=True)
    return path


def file_path(stored_filename: str) -> Path:
    base = upload_dir().resolve()
    path = (base / stored_filename).resolve()
    if base not in path.parents:  # defence against path traversal
        raise HTTPException(status_code=400, detail="Invalid file path")
    return path


def save_upload(file: UploadFile) -> tuple[str, str, str, int]:
    """Validate and store an upload. Returns (original_name, stored_name, content_type, size)."""
    original = Path(file.filename or "").name
    ext = Path(original).suffix.lower()
    if ext not in CONTENT_TYPES:
        raise HTTPException(status_code=415, detail="Only PDF, DOC and DOCX files are allowed")

    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    stored = f"{uuid4().hex}{ext}"
    dest = file_path(stored)
    size = 0
    head = b""

    try:
        with dest.open("wb") as out:
            while chunk := file.file.read(CHUNK):
                if not head:
                    head = chunk[:8]
                size += len(chunk)
                if size > max_bytes:
                    raise HTTPException(
                        status_code=413, detail=f"File too large (max {settings.MAX_UPLOAD_MB} MB)"
                    )
                out.write(chunk)
        if size == 0:
            raise HTTPException(status_code=400, detail="Uploaded file is empty")
        if not head.startswith(MAGIC_BYTES[ext]):
            raise HTTPException(status_code=415, detail="File content does not match its extension")
    except HTTPException:
        dest.unlink(missing_ok=True)
        raise

    return original, stored, CONTENT_TYPES[ext], size


def delete_file(stored_filename: str) -> None:
    file_path(stored_filename).unlink(missing_ok=True)
