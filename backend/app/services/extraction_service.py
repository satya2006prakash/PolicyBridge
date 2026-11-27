"""
PolicyBridge AI — PDF extraction service (Phase 3)
Uses PyMuPDF to extract text page by page with quality assessment,
heading/paragraph preservation, and a Phase 2 OCR fallback interface.
"""
import logging
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)

try:
    import pymupdf as fitz
    PYMUPDF_AVAILABLE = True
except ImportError:
    PYMUPDF_AVAILABLE = False
    logger.warning("PyMuPDF not installed. PDF extraction will not work.")


# ---------------------------------------------------------------------------
# Phase 2 OCR Fallback Interface
# ---------------------------------------------------------------------------

class OCRProvider(ABC):
    """Abstract OCR interface to support Tesseract or cloud OCR in Phase 2."""

    @abstractmethod
    def is_available(self) -> bool:
        """Return True if an OCR backend is configured and operational."""

    @abstractmethod
    def extract_page_text(self, page_image_bytes: bytes, page_number: int) -> str:
        """Extract text from a rendered PDF page image."""


class Phase2StubOCRProvider(OCRProvider):
    """Default MVP stub: flags scanned pages for Phase 2 OCR rather than silently omitting them."""

    def is_available(self) -> bool:
        return False

    def extract_page_text(self, page_image_bytes: bytes, page_number: int) -> str:
        raise NotImplementedError(
            f"OCR is scheduled for Phase 2 (Tesseract integration). Page {page_number} cannot be OCR-processed yet."
        )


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

    ocr = ocr_provider or Phase2StubOCRProvider()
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

                if char_count == 0 and image_count > 0:
                    if ocr.is_available():
                        pix = page.get_pixmap(dpi=200)
                        text = ocr.extract_page_text(pix.tobytes("png"), page_number)
                        char_count = len(text.strip())
                        method = "ocr"
                        quality = "normal" if char_count >= 50 else "low"
                        warning = None if quality == "normal" else f"Page {page_number}: Low OCR text extracted ({char_count} chars)."
                    else:
                        quality = "needs_ocr"
                        warning = (
                            f"Page {page_number}: No extractable text; contains {image_count} image(s). "
                            "Scanned/image-only page requires OCR (Phase 2)."
                        )
                elif char_count == 0:
                    quality = "empty"
                    warning = f"Page {page_number}: No extractable text found (blank or non-text page)."
                elif char_count < 50:
                    quality = "low"
                    warning = f"Page {page_number}: Very little text extracted ({char_count} chars). Content may be incomplete."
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
