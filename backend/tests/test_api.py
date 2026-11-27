"""
PolicyBridge AI — Phase 2 Backend Tests
Covers authentication, RBAC, document upload/download, private storage,
cross-user data boundaries, and DB persistence across restarts.
"""
import pymupdf
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.security import hash_password
from app.models.models import Base, User
from tests.conftest import client, seed_user as _seed_user, login_user as _login


def _make_minimal_pdf(text: str = "Hello Policy") -> bytes:
    """Create a valid PDF in memory using PyMuPDF."""
    import pymupdf

    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


# ---------------------------------------------------------------------------
# Phase 2: Authentication Tests
# ---------------------------------------------------------------------------

class TestAuth:
    def test_login_success_and_me(self):
        _seed_user("Analyst One", "analyst1@test.com", "Pass1234!", "analyst")
        token = _login("analyst1@test.com", "Pass1234!")
        r = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200
        assert r.json()["email"] == "analyst1@test.com"
        assert r.json()["role"] == "analyst"

    def test_login_wrong_password(self):
        _seed_user("Analyst Two", "analyst2@test.com", "Pass1234!", "analyst")
        r = client.post("/api/v1/auth/login", json={"email": "analyst2@test.com", "password": "wrong"})
        assert r.status_code == 401

    def test_me_requires_auth(self):
        r = client.get("/api/v1/auth/me")
        assert r.status_code == 401

    def test_deactivated_user_cannot_login(self):
        _seed_user("Inactive", "inactive@test.com", "Pass1234!", "analyst", is_active=False)
        r = client.post("/api/v1/auth/login", json={"email": "inactive@test.com", "password": "Pass1234!"})
        assert r.status_code == 403

    def test_change_password(self):
        _seed_user("User CP", "cp@test.com", "OldPass123!", "analyst")
        token = _login("cp@test.com", "OldPass123!")
        r = client.post(
            "/api/v1/auth/change-password",
            json={"current_password": "OldPass123!", "new_password": "NewPass456!"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r.status_code == 200
        assert client.post("/api/v1/auth/login", json={"email": "cp@test.com", "password": "NewPass456!"}).status_code == 200


# ---------------------------------------------------------------------------
# Phase 2: RBAC & Admin Tests
# ---------------------------------------------------------------------------

class TestRBAC:
    def test_analyst_cannot_access_users_or_audit(self):
        _seed_user("Admin", "admin@test.com", "Admin1234!", "admin")
        _seed_user("Analyst", "analyst@test.com", "User1234!", "analyst")
        analyst_token = _login("analyst@test.com", "User1234!")

        assert client.get("/api/v1/users", headers={"Authorization": f"Bearer {analyst_token}"}).status_code == 403
        assert client.get("/api/v1/audit-logs", headers={"Authorization": f"Bearer {analyst_token}"}).status_code == 403

    def test_admin_can_create_and_deactivate_user(self):
        _seed_user("Admin", "admin@test.com", "Admin1234!", "admin")
        admin_token = _login("admin@test.com", "Admin1234!")

        r = client.post(
            "/api/v1/users",
            json={"name": "Reviewer One", "email": "rev@test.com", "password": "User1234!", "role": "reviewer"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert r.status_code == 201
        user_id = r.json()["id"]

        r2 = client.patch(
            f"/api/v1/users/{user_id}/status",
            json={"is_active": False},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert r2.status_code == 200
        assert r2.json()["is_active"] is False

    def test_reviewer_cannot_upload_document(self):
        _seed_user("Reviewer", "rev@test.com", "User1234!", "reviewer")
        rev_token = _login("rev@test.com", "User1234!")
        pdf_bytes = _make_minimal_pdf()
        r = client.post(
            "/api/v1/documents",
            data={"title": "Rev Upload", "jurisdiction": "central", "document_type": "other"},
            files={"file": ("rev.pdf", pdf_bytes, "application/pdf")},
            headers={"Authorization": f"Bearer {rev_token}"},
        )
        assert r.status_code == 403


# ---------------------------------------------------------------------------
# Phase 2: Document Upload, Retrieval & Data Boundary Tests
# ---------------------------------------------------------------------------

class TestDocumentsAndIsolation:
    def test_upload_and_download_pdf(self):
        _seed_user("Analyst A", "a@test.com", "Pass1234!", "analyst")
        token_a = _login("a@test.com", "Pass1234!")
        pdf_bytes = _make_minimal_pdf("Applicants must submit two consecutive monthly salary slips.")

        r = client.post(
            "/api/v1/documents",
            data={
                "title": "Housing Assistance Policy",
                "department": "Housing Dept",
                "jurisdiction": "state",
                "domain": "Housing Assistance",
                "document_type": "scheme_guideline",
            },
            files={"file": ("housing.pdf", pdf_bytes, "application/pdf")},
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert r.status_code == 201, r.text
        doc = r.json()
        assert doc["title"] == "Housing Assistance Policy"
        assert doc["processing_status"] == "extracted"
        assert doc["total_pages"] == 1

        # Download returns exact PDF bytes
        dl = client.get(f"/api/v1/documents/{doc['id']}/download", headers={"Authorization": f"Bearer {token_a}"})
        assert dl.status_code == 200
        assert dl.content == pdf_bytes

    def test_cross_user_document_isolation(self):
        """Essential Test Case #10: Analyst B cannot access Analyst A's document."""
        _seed_user("Analyst A", "a@test.com", "Pass1234!", "analyst")
        _seed_user("Analyst B", "b@test.com", "Pass1234!", "analyst")
        token_a = _login("a@test.com", "Pass1234!")
        token_b = _login("b@test.com", "Pass1234!")

        pdf_bytes = _make_minimal_pdf("Private Policy Draft A")
        up = client.post(
            "/api/v1/documents",
            data={"title": "Analyst A Doc", "jurisdiction": "central", "document_type": "other"},
            files={"file": ("a.pdf", pdf_bytes, "application/pdf")},
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert up.status_code == 201
        doc_id = up.json()["id"]

        # Analyst B list should not include Analyst A's document
        list_b = client.get("/api/v1/documents", headers={"Authorization": f"Bearer {token_b}"})
        assert list_b.status_code == 200
        assert all(d["id"] != doc_id for d in list_b.json())

        # Direct read, pages, download, and extract by Analyst B must return 403
        assert client.get(f"/api/v1/documents/{doc_id}", headers={"Authorization": f"Bearer {token_b}"}).status_code == 403
        assert client.get(f"/api/v1/documents/{doc_id}/pages", headers={"Authorization": f"Bearer {token_b}"}).status_code == 403
        assert client.get(f"/api/v1/documents/{doc_id}/download", headers={"Authorization": f"Bearer {token_b}"}).status_code == 403
        assert client.post(f"/api/v1/documents/{doc_id}/extract", headers={"Authorization": f"Bearer {token_b}"}).status_code == 403

    def test_upload_non_pdf_and_empty_rejected(self):
        _seed_user("Analyst", "a@test.com", "Pass1234!", "analyst")
        token = _login("a@test.com", "Pass1234!")

        r1 = client.post(
            "/api/v1/documents",
            data={"title": "Bad", "jurisdiction": "central", "document_type": "other"},
            files={"file": ("test.txt", b"Hello", "text/plain")},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r1.status_code == 400

        r2 = client.post(
            "/api/v1/documents",
            data={"title": "Fake PDF", "jurisdiction": "central", "document_type": "other"},
            files={"file": ("fake.pdf", b"NOT_A_PDF", "application/pdf")},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r2.status_code == 400

        r3 = client.post(
            "/api/v1/documents",
            data={"title": "Empty", "jurisdiction": "central", "document_type": "other"},
            files={"file": ("empty.pdf", b"", "application/pdf")},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r3.status_code == 400

    def test_duplicate_pdf_rejected(self):
        _seed_user("Analyst", "a@test.com", "Pass1234!", "analyst")
        token = _login("a@test.com", "Pass1234!")
        pdf_bytes = _make_minimal_pdf("Unique Content 123")

        r1 = client.post(
            "/api/v1/documents",
            data={"title": "Doc 1", "jurisdiction": "central", "document_type": "other"},
            files={"file": ("doc1.pdf", pdf_bytes, "application/pdf")},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r1.status_code == 201

        r2 = client.post(
            "/api/v1/documents",
            data={"title": "Doc 2", "jurisdiction": "central", "document_type": "other"},
            files={"file": ("doc2.pdf", pdf_bytes, "application/pdf")},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r2.status_code == 409


# ---------------------------------------------------------------------------
# Phase 2: Dashboard & Persistence Tests
# ---------------------------------------------------------------------------

class TestDashboardAndPersistence:
    def test_dashboard_stats_returns_zeros(self):
        _seed_user("Admin", "admin@test.com", "Admin1234!", "admin")
        token = _login("admin@test.com", "Admin1234!")
        r = client.get("/api/v1/dashboard/stats", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200
        data = r.json()
        assert data["total_documents"] == 0
        assert data["analyses_completed"] == 0
        assert data["potential_barriers_identified"] == 0

    def test_health_check(self):
        r = client.get("/health")
        assert r.status_code == 200
        assert r.json()["status"] == "healthy"

    def test_sqlite_file_survives_engine_restart(self, tmp_path):
        """Phase 2 Acceptance: Database data survives application restarts."""
        db_file = tmp_path / "persist.db"
        url = f"sqlite:///{db_file}"

        eng1 = create_engine(url, connect_args={"check_same_thread": False})
        Base.metadata.create_all(bind=eng1)
        S1 = sessionmaker(bind=eng1)
        s1 = S1()
        s1.add(User(name="Persisted", email="persist@test.com", password_hash=hash_password("Pass1234!"), role="analyst"))
        s1.commit()
        s1.close()
        eng1.dispose()

        # Simulate restart with new engine pointing to same file
        eng2 = create_engine(url, connect_args={"check_same_thread": False})
        S2 = sessionmaker(bind=eng2)
        s2 = S2()
        found = s2.query(User).filter(User.email == "persist@test.com").first()
        s2.close()
        eng2.dispose()

        assert found is not None
        assert found.name == "Persisted"
