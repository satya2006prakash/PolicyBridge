"""
PolicyBridge AI — Phase 3 Document Extraction Tests
Covers Essential Test Cases #1–4:
1. Normal multi-page text PDF
2. Scanned / image-only PDF (flagged needs_ocr, not omitted)
3. Corrupt PDF & encrypted PDF (rejected cleanly)
4. Mixed / blank page structure (all pages kept with exact page numbers)
5. OCRProvider Phase 2 fallback interface
6. Re-extraction endpoint
"""
import io
import pymupdf
import pytest

from app.services.extraction_service import extract_pages, OCRProvider
from tests.conftest import client, seed_user as _seed_user, login_user as _login


def _make_multipage_pdf() -> bytes:
    doc = pymupdf.open()
    p1 = doc.new_page()
    p1.insert_text((72, 72), "SECTION 1: ELIGIBILITY\nApplicants must be residents of the state for at least 3 years.")
    p2 = doc.new_page()
    p2.insert_text((72, 72), "SECTION 2: INCOME VERIFICATION\nApplicants must submit two consecutive monthly salary slips.")
    p3 = doc.new_page()
    p3.insert_text((72, 72), "SECTION 3: SUBMISSION\nSubmit completed forms to the district office within 30 days.")
    b = doc.tobytes()
    doc.close()
    return b


def _make_scanned_image_pdf() -> bytes:
    """Create a 1-page PDF containing only a raster image and no text layer."""
    from PIL import Image

    img = Image.new("RGB", (200, 100), color=(240, 240, 240))
    buf = io.BytesIO()
    img.save(buf, format="PNG")

    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_image(pymupdf.Rect(50, 50, 250, 150), stream=buf.getvalue())
    b = doc.tobytes()
    doc.close()
    return b


def _make_mixed_structure_pdf() -> bytes:
    """Page 1 has text, Page 2 is completely blank, Page 3 has text."""
    doc = pymupdf.open()
    p1 = doc.new_page()
    p1.insert_text((72, 72), "Page 1: Introduction to the Housing Scheme and eligibility criteria for beneficiaries.")
    doc.new_page()  # Blank Page 2
    p3 = doc.new_page()
    p3.insert_text((72, 72), "Page 3: Required verification documents and appeal procedures for rejected applicants.")
    b = doc.tobytes()
    doc.close()
    return b


def _make_encrypted_pdf() -> bytes:
    doc = pymupdf.open()
    p = doc.new_page()
    p.insert_text((72, 72), "Confidential Policy Text")
    b = doc.tobytes(
        encryption=pymupdf.PDF_ENCRYPT_AES_256,
        user_pw="secret123",
        owner_pw="owner123",
    )
    doc.close()
    return b


class TestPhase3Extraction:
    def test_normal_multipage_pdf_upload_and_preview(self):
        _seed_user("Analyst", "analyst@test.com", "Pass1234!", "analyst")
        token = _login("analyst@test.com", "Pass1234!")

        pdf_bytes = _make_multipage_pdf()
        r = client.post(
            "/api/v1/documents",
            data={"title": "Multi-page Housing Policy", "jurisdiction": "state", "document_type": "scheme_guideline"},
            files={"file": ("policy.pdf", pdf_bytes, "application/pdf")},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r.status_code == 201, r.text
        doc = r.json()
        assert doc["total_pages"] == 3
        assert doc["processing_status"] == "extracted"

        pages_resp = client.get(f"/api/v1/documents/{doc['id']}/pages", headers={"Authorization": f"Bearer {token}"})
        assert pages_resp.status_code == 200
        pages = pages_resp.json()
        assert [p["page_number"] for p in pages] == [1, 2, 3]
        assert "ELIGIBILITY" in pages[0]["extracted_text"]
        assert "salary slips" in pages[1]["extracted_text"]
        assert "district office" in pages[2]["extracted_text"]
        assert all(p["extraction_quality"] == "normal" for p in pages)

    def test_scanned_pdf_flagged_needs_ocr_and_not_omitted(self):
        _seed_user("Analyst", "analyst@test.com", "Pass1234!", "analyst")
        token = _login("analyst@test.com", "Pass1234!")

        pdf_bytes = _make_scanned_image_pdf()
        r = client.post(
            "/api/v1/documents",
            data={"title": "Scanned Circular", "jurisdiction": "central", "document_type": "circular"},
            files={"file": ("scanned.pdf", pdf_bytes, "application/pdf")},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r.status_code == 201, r.text
        doc = r.json()
        assert doc["total_pages"] == 1
        assert doc["extraction_warnings"] and "OCR" in doc["extraction_warnings"][0]

        pages = client.get(f"/api/v1/documents/{doc['id']}/pages", headers={"Authorization": f"Bearer {token}"}).json()
        assert len(pages) == 1
        assert pages[0]["page_number"] == 1
        assert pages[0]["extraction_quality"] == "needs_ocr"
        assert "OCR" in (pages[0]["extraction_warning"] or "")

    def test_corrupt_and_encrypted_pdfs_rejected(self):
        _seed_user("Analyst", "analyst@test.com", "Pass1234!", "analyst")
        token = _login("analyst@test.com", "Pass1234!")

        corrupt = b"%PDF-1.4\n%%corrupt-garbage-bytes-not-a-valid-xref"
        r1 = client.post(
            "/api/v1/documents",
            data={"title": "Corrupt PDF", "jurisdiction": "central", "document_type": "other"},
            files={"file": ("corrupt.pdf", corrupt, "application/pdf")},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r1.status_code == 400
        assert "corrupt" in r1.json()["detail"].lower()

        encrypted = _make_encrypted_pdf()
        r2 = client.post(
            "/api/v1/documents",
            data={"title": "Encrypted PDF", "jurisdiction": "central", "document_type": "other"},
            files={"file": ("enc.pdf", encrypted, "application/pdf")},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r2.status_code == 400
        assert "encrypted" in r2.json()["detail"].lower()

    def test_mixed_blank_page_structure_preserves_page_numbers(self):
        _seed_user("Analyst", "analyst@test.com", "Pass1234!", "analyst")
        token = _login("analyst@test.com", "Pass1234!")

        pdf_bytes = _make_mixed_structure_pdf()
        r = client.post(
            "/api/v1/documents",
            data={"title": "Mixed Structure Policy", "jurisdiction": "central", "document_type": "rules"},
            files={"file": ("mixed.pdf", pdf_bytes, "application/pdf")},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r.status_code == 201
        doc = r.json()
        assert doc["total_pages"] == 3

        pages = client.get(f"/api/v1/documents/{doc['id']}/pages", headers={"Authorization": f"Bearer {token}"}).json()
        assert [p["page_number"] for p in pages] == [1, 2, 3]
        assert pages[0]["extraction_quality"] == "normal"
        assert pages[1]["extraction_quality"] == "empty"
        assert pages[2]["extraction_quality"] == "normal"

    def test_ocr_provider_fallback_interface(self):
        class MockOCR(OCRProvider):
            def is_available(self) -> bool:
                return True

            def extract_page_text(self, page_image_bytes: bytes, page_number: int) -> str:
                assert len(page_image_bytes) > 0
                return f"OCR extracted text for page {page_number} containing sufficient policy details."

        pdf_bytes = _make_scanned_image_pdf()
        pages = extract_pages(pdf_bytes, ocr_provider=MockOCR())
        assert len(pages) == 1
        assert pages[0]["extraction_method"] == "ocr"
        assert pages[0]["extraction_quality"] == "normal"
        assert "OCR extracted text" in pages[0]["text"]

    def test_re_extract_endpoint(self):
        _seed_user("Analyst", "analyst@test.com", "Pass1234!", "analyst")
        token = _login("analyst@test.com", "Pass1234!")

        r = client.post(
            "/api/v1/documents",
            data={"title": "Re-extract Test", "jurisdiction": "central", "document_type": "act"},
            files={"file": ("act.pdf", _make_multipage_pdf(), "application/pdf")},
            headers={"Authorization": f"Bearer {token}"},
        )
        doc_id = r.json()["id"]

        re_r = client.post(f"/api/v1/documents/{doc_id}/extract", headers={"Authorization": f"Bearer {token}"})
        assert re_r.status_code == 200
        assert re_r.json()["total_pages"] == 3
