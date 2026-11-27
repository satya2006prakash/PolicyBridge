"""
PolicyBridge AI — Document service
Handles private file storage, file validation, and storage operations.
"""
import hashlib
import logging
import os
import uuid
from pathlib import Path
from typing import Optional

from fastapi import UploadFile, HTTPException, status

from app.core.config import settings

logger = logging.getLogger(__name__)

# Allowed PDF MIME types
ALLOWED_MIME_TYPES = {"application/pdf"}
# PDF magic bytes
PDF_MAGIC = b"%PDF"
MAX_FILE_SIZE = settings.max_upload_size_mb * 1024 * 1024


def _get_storage_dir() -> Path:
    path = Path(settings.storage_path)
    path.mkdir(parents=True, exist_ok=True)
    return path


def validate_pdf_file(file: UploadFile, content: bytes) -> None:
    """Validate file type, extension, size, and PDF magic bytes."""
    # Extension check
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF files are accepted. Please upload a .pdf file.",
        )

    # Size check
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds the maximum size of {settings.max_upload_size_mb} MB.",
        )

    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded file is empty.",
        )

    # PDF magic bytes check
    if not content.startswith(PDF_MAGIC):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File does not appear to be a valid PDF (magic bytes check failed).",
        )

    # Structural PDF readability & encryption check via PyMuPDF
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
                detail="Encrypted or password-protected PDFs cannot be processed. Please upload an unencrypted PDF.",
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


def save_file(content: bytes, original_filename: str) -> str:
    """
    Save file to private storage with a UUID-based key.
    Returns the storage key (internal path, never exposed to frontend).
    """
    storage_dir = _get_storage_dir()
    file_key = f"{uuid.uuid4()}.pdf"
    file_path = storage_dir / file_key
    file_path.write_bytes(content)
    logger.info(f"Saved document file: {file_key} ({len(content)} bytes)")
    return file_key


def read_file(file_storage_key: str) -> bytes:
    """Read a stored file by its storage key."""
    storage_dir = _get_storage_dir()
    file_path = storage_dir / file_storage_key
    if not file_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document file not found in storage.",
        )
    return file_path.read_bytes()


def delete_file(file_storage_key: str) -> None:
    """Delete a stored file."""
    storage_dir = _get_storage_dir()
    file_path = storage_dir / file_storage_key
    if file_path.exists():
        file_path.unlink()
        logger.info(f"Deleted document file: {file_storage_key}")
