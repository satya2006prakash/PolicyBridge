"""
PolicyBridge AI — PDF extraction service (Phase 3)
Uses PyMuPDF to extract text page by page with quality assessment,
heading/paragraph preservation, and a Phase 2 OCR fallback interface.
"""
import logging
import base64
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

try:
    import pymupdf as fitz
    PYMUPDF_AVAILABLE = True
except ImportError:
    PYMUPDF_AVAILABLE = False
    logger.warning("PyMuPDF not installed. PDF extraction will not work.")


# ---------------------------------------------------------------------------
# OCR Provider Interface & Gemini Vision Implementation
# ---------------------------------------------------------------------------

class OCRProvider(ABC):
    """Abstract OCR interface."""

    @abstractmethod
    def is_available(self) -> bool:
        """Return True if an OCR backend is configured and operational."""

    @abstractmethod
    def extract_page_text(self, page_image_bytes: bytes, page_number: int) -> str:
        """Extract text from a rendered PDF page image."""


class GeminiVisionOCRProvider(OCRProvider):
    """Uses Google Gemini Vision to extract and transcribe text from scanned/image pages."""

    def is_available(self) -> bool:
        return bool(settings.llm_configured)

    def extract_page_text(self, page_image_bytes: bytes, page_number: int) -> str:
        if not self.is_available():
            return ""
        try:
            b64 = base64.b64encode(page_image_bytes).decode("utf-8")
            model_name = settings.llm_model
            if not model_name.startswith("models/"):
                model_name = f"models/{model_name}"

            url = f"https://generativelanguage.googleapis.com/v1beta/{model_name}:generateContent"
            payload = {
                "contents": [
                    {
                        "parts": [
                            {
                                "text": (
                                    "Extract and transcribe all text from this government policy page accurately and completely. "
                                    "Capture every rule, eligibility criterion, required document, procedure, and heading. "
                                    "Preserve the document's structure. Return only the extracted text without any conversational preamble."
                                )
                            },
                            {
                                "inline_data": {
                                    "mime_type": "image/png",
                                    "data": b64,
                                }
                            },
                        ]
                    }
                ],
                "generationConfig": {
                    "temperature": 0.0,
                    "maxOutputTokens": 4096,
                },
            }
            res = httpx.post(url, params={"key": settings.gemini_api_key}, json=payload, timeout=60.0)
            if res.status_code == 200:
                data = res.json()
                candidates = data.get("candidates") or []
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts") or []
                    text = "".join(p.get("text", "") for p in parts).strip()
                    logger.info(f"Gemini OCR extracted {len(text)} chars from page {page_number}")
                    return text
            else:
                logger.warning(f"Gemini OCR HTTP {res.status_code} on page {page_number}: {res.text[:200]}")
        except Exception as e:
            logger.warning(f"Gemini OCR error on page {page_number}: {e}")
        return ""


class Phase2StubOCRProvider(OCRProvider):
    """Default stub fallback if LLM is not configured."""

    def is_available(self) -> bool:
        return False

    def extract_page_text(self, page_image_bytes: bytes, page_number: int) -> str:
        return ""


def _extract_structured_page_text(page) -> str:
    """
    Extract text preserving paragraph/block boundaries where possible.
    Blocks are sorted top-to-bottom, left-to-right.
    """
    blocks = page.get_text("blocks")
    # Text blocks have block_type == 0: (x0, y0, x1, y1, text, block_no, block_type)
    text_blocks = [b for b in blocks if len(b) >= 7 and b[6] == 0 and (b[4] or "").strip()]
    if not text_blocks:
        return page.get_text("text") or ""

    text_blocks.sort(key=lambda b: (round(b[1], 1), round(b[0], 1)))
    return "\n\n".join(b[4].strip() for b in text_blocks)


def extract_pages(
    pdf_bytes: bytes,
    ocr_provider: Optional[OCRProvider] = None,
) -> List[Dict[str, Any]]:
    """
    Extract text from all pages of a PDF.
    Preserves exact 1-indexed page numbers and never silently omits any page.
    """
    if not PYMUPDF_AVAILABLE:
        raise RuntimeError("PyMuPDF is not installed. Run: pip install pymupdf")

    ocr = ocr_provider or (GeminiVisionOCRProvider() if settings.llm_configured else Phase2StubOCRProvider())
    pages: List[Dict[str, Any]] = []
    warnings: List[str] = []

    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    except Exception as e:
        raise ValueError(f"Could not open PDF: {e}")

    try:
        if doc.is_encrypted:
            raise ValueError("PDF is encrypted and cannot be processed. Please provide an unencrypted PDF.")

        total_pages = doc.page_count

        for page_idx in range(total_pages):
            page_number = page_idx + 1
            try:
                page = doc.load_page(page_idx)
                text = _extract_structured_page_text(page)
                char_count = len(text.strip())
                image_count = len(page.get_images(full=False))
                method = "pymupdf"

                # If text is empty or very sparse and page has images (or is a scanned doc), run OCR
                if char_count < 50 and ocr.is_available():
                    try:
                        pix = page.get_pixmap(dpi=150)
                        ocr_text = ocr.extract_page_text(pix.tobytes("png"), page_number)
                        if len(ocr_text.strip()) > char_count:
                            text = ocr_text
                            char_count = len(text.strip())
                            method = "gemini_ocr"
                    except Exception as ocr_err:
                        logger.warning(f"OCR execution failed on page {page_number}: {ocr_err}")

                if char_count == 0:
                    quality = "empty"
                    warning = f"Page {page_number}: No text extracted from page."
                elif char_count < 50:
                    quality = "low"
                    warning = f"Page {page_number}: Low text extracted ({char_count} chars)."
                else:
                    quality = "normal"
                    warning = None

                if warning:
                    warnings.append(warning)

                pages.append({
                    "page_number": page_number,
                    "text": text,
                    "extraction_method": method,
                    "extraction_quality": quality,
                    "extraction_warning": warning,
                    "char_count": char_count,
                })
            except Exception as e:
                warning = f"Page {page_number}: Extraction error — {str(e)}"
                warnings.append(warning)
                pages.append({
                    "page_number": page_number,
                    "text": "",
                    "extraction_method": "pymupdf",
                    "extraction_quality": "empty",
                    "extraction_warning": warning,
                    "char_count": 0,
                })
    finally:
        doc.close()

    if warnings:
        logger.warning(f"PDF extraction had {len(warnings)} warning(s)")

    return pages


def get_page_count(pdf_bytes: bytes) -> int:
    """Return the total number of pages in the PDF."""
    if not PYMUPDF_AVAILABLE:
        return 0
    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        count = doc.page_count
        doc.close()
        return count
    except Exception:
        return 0
