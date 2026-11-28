"""
PolicyBridge AI — Document service
Handles private file storage, file validation, and storage operations.

Storage strategy:
- Production (Postgres / Supabase): PDF bytes stored in the `file_content`
  column of `policy_documents`. No local disk required.
- Local development (SQLite): PDF bytes written to `settings.storage_path`
  as before, so local workflows are unchanged.
"""
import hashlib
import logging
import uuid
from pathlib import Path

from fastapi import UploadFile, HTTPException, status

from app.core.config import settings

logger = logging.getLogger(__name__)

PDF_MAGIC = b"%PDF"
MAX_FILE_SIZE = settings.max_upload_size_mb * 1024 * 1024

# True when running against Postgres (production / Render).
# In that case we store PDFs in the DB, not on disk.
_USE_DB_STORAGE = not settings.is_sqlite


def _get_storage_dir() -> Path:
    path = Path(settings.storage_path)
    path.mkdir(parents=True, exist_ok=True)
    return path


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def validate_pdf_file(file: UploadFile, content: bytes) -> None:
    """Validate file type, extension, size, and PDF magic bytes."""
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF files are accepted. Please upload a .pdf file.",
        )
    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded file is empty.",
        )
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds the maximum size of {settings.max_upload_size_mb} MB.",
        )
    if not content.startswith(PDF_MAGIC):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File does not appear to be a valid PDF (magic bytes check failed).",
        )
    # Structural check via PyMuPDF
    try:
        import pymupdf
        doc = pymupdf.open(stream=content, filetype="pdf")
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded PDF is corrupt or cannot be parsed.",
        )
    try:
        if doc.is_encrypted:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Encrypted or password-protected PDFs cannot be processed.",
            )
        if doc.page_count == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The uploaded PDF contains zero pages.",
            )
    finally:
        doc.close()


def compute_file_hash(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


# ---------------------------------------------------------------------------
# Storage helpers
# ---------------------------------------------------------------------------

def save_file(content: bytes, original_filename: str) -> str:
    """
    Persist the PDF.

    - Postgres mode: returns a sentinel key ("db:<uuid>"); actual bytes are
      stored by the caller on the ORM object's `file_content` column.
    - SQLite mode: writes bytes to disk and returns the filename key.
    """
    file_key = f"{uuid.uuid4()}.pdf"
    if _USE_DB_STORAGE:
        # Bytes will be set on doc.file_content by the route handler.
        logger.info(f"DB-storage mode: key={file_key} size={len(content)}")
        return f"db:{file_key}"
    # Local disk
    storage_dir = _get_storage_dir()
    file_path = storage_dir / file_key
    file_path.write_bytes(content)
    logger.info(f"Disk-storage mode: saved {file_key} ({len(content)} bytes)")
    return file_key


def read_file_content(file_storage_key: str, file_content_bytes=None) -> bytes:
    """
    Read PDF bytes.
    - If `file_content_bytes` is provided (from DB column), return it directly.
    - Otherwise fall back to disk (local dev).
    """
    if file_content_bytes is not None:
        return bytes(file_content_bytes)
    # Disk fallback (local SQLite dev)
    storage_dir = _get_storage_dir()
    disk_key = file_storage_key.removeprefix("db:")
    file_path = storage_dir / disk_key
    if not file_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document file not found in storage.",
        )
    return file_path.read_bytes()


# Keep old name for backward compatibility with any code that imports it
def read_file(file_storage_key: str) -> bytes:
    return read_file_content(file_storage_key)


def delete_file(file_storage_key: str) -> None:
    """Delete a stored file (no-op for DB storage; deletes from disk in local dev)."""
    if _USE_DB_STORAGE:
        return  # DB row deletion cascades via ORM
    storage_dir = _get_storage_dir()
    disk_key = file_storage_key.removeprefix("db:")
    file_path = storage_dir / disk_key
    if file_path.exists():
        file_path.unlink()
        logger.info(f"Deleted document file: {file_storage_key}")
