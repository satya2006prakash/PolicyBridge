"""
PolicyBridge AI — Phase 6 & Phase 7 Tests
Tests:
- Finding draft editing, mark insufficient evidence, recommendation editing
- Submit for review -> Review Queue -> Approve / Reject / Request Changes
- Mandatory comment enforcement on reject / request_changes
- Essential Test Case #11: Cannot approve already rejected finding
- Reviewer cannot access unsubmitted draft findings
- Essential Test Case #12: Reviewed report contains ONLY approved findings
- Draft vs Reviewed report permissions (Analyst cannot create Reviewed report)
- Generated PDF parses cleanly via PyMuPDF and preserves source citations & disclaimers
- Full audit trail persistence
"""
import pymupdf

from app.models.models import (
    PolicyDocument, DocumentPage, Analysis,
    PolicyRequirement, BarrierFinding, EvidenceReference, Recommendation,
)
from tests.conftest import client, TestingSessionLocal, seed_user, login_user


def _setup_completed_analysis():
    """Create a real document + pages + completed analysis with 2 barrier findings (draft)."""
    admin = seed_user("Admin", "admin@test.com", "Admin1234!", "admin")
    analyst = seed_user("Analyst", "analyst@test.com", "Pass1234!", "analyst")
    reviewer = seed_user("Reviewer", "reviewer@test.com", "Pass1234!", "reviewer")

    db = TestingSessionLocal()
    doc = PolicyDocument(
        title="Urban Housing Assistance Guidelines",
        department="Housing Department",
        jurisdiction="state",
        domain="Housing Assistance",
        document_type="scheme_guideline",
        file_storage_key="dummy.pdf",
        file_hash="abc12345",
        file_name="housing.pdf",
        total_pages=2,
        uploaded_by=analyst.id,
        processing_status="ready",
    )
    db.add(doc)
    db.flush()

    db.add(DocumentPage(
        document_id=doc.id, page_number=1,
        extracted_text="Applicants must submit two consecutive monthly salary slips for income verification.",
        extraction_quality="normal", char_count=85,
    ))
    db.add(DocumentPage(
        document_id=doc.id, page_number=2,
        extracted_text="Applications are accepted exclusively through the online web portal.",
        extraction_quality="normal", char_count=68,
    ))

    analysis = Analysis(document_id=doc.id, initiated_by=analyst.id, status="completed")
    db.add(analysis)
    db.flush()

    req1 = PolicyRequirement(
        document_id=doc.id, analysis_id=analysis.id,
        title="Salary slip income requirement",
        requirement_text="Applicants must submit two consecutive monthly salary slips for income verification.",
        requirement_type="documentation", mandatory_status="mandatory",
        page_number=1, section_reference="Income Verification",
        evidence_quote="Applicants must submit two consecutive monthly salary slips",
        extraction_status="verified",
    )
    req2 = PolicyRequirement(
        document_id=doc.id, analysis_id=analysis.id,
        title="Online-only submission",
        requirement_text="Applications are accepted exclusively through the online web portal.",
        requirement_type="procedure", mandatory_status="mandatory",
        page_number=2, section_reference="Submission",
        evidence_quote="accepted exclusively through the online web portal",
        extraction_status="verified",
    )
    db.add_all([req1, req2])
    db.flush()

    f1 = BarrierFinding(
        requirement_id=req1.id, analysis_id=analysis.id,
        category="documentation",
        title="Potential income-documentation barrier",
        explanation="Self-employed or daily-wage workers may lack monthly salary slips.",
        affected_groups_json=[{"group": "Daily-wage workers", "reasoning": "Paid informally", "basis": "reasoned_inference"}],
        impact_text="May delay or block eligible informal workers.",
        policy_objective="Verify applicant income",
        confidence_score=0.82, confidence_label="medium",
        confidence_explanation="Clear requirement; field impact unmeasured.",
        evidence_status="verified", review_status="draft", created_by=analyst.id,
    )
    f2 = BarrierFinding(
        requirement_id=req2.id, analysis_id=analysis.id,
        category="accessibility",
        title="Potential digital-only accessibility barrier",
        explanation="Applicants without internet access may face difficulty submitting online.",
        affected_groups_json=[{"group": "Low-connectivity households", "reasoning": "No offline desk", "basis": "reasoned_inference"}],
        impact_text="May exclude applicants without digital devices.",
        policy_objective="Digitize application intake",
        confidence_score=0.78, confidence_label="medium",
        evidence_status="verified", review_status="draft", created_by=analyst.id,
    )
    db.add_all([f1, f2])
    db.flush()

    db.add(EvidenceReference(
        finding_id=f1.id, document_id=doc.id, page_number=1,
        quote="Applicants must submit two consecutive monthly salary slips for income verification.",
        section_reference="Income Verification", verification_status="verified",
    ))
    db.add(EvidenceReference(
        finding_id=f2.id, document_id=doc.id, page_number=2,
        quote="Applications are accepted exclusively through the online web portal.",
        section_reference="Submission", verification_status="verified",
    ))

    db.add(Recommendation(
        finding_id=f1.id,
        proposal="Consider accepting bank statements or authorised income certificates alongside salary slips.",
        rationale="Accommodates informal-sector applicants.",
        expected_benefit="Reduces documentation exclusions.",
        safeguards_json=["Verify via official income certificate or bank passbook"],
        risks_json=["Requires clerk training"],
        status="draft",
    ))
    db.add(Recommendation(
        finding_id=f2.id,
        proposal="Provide assisted kiosk or paper intake alongside the online portal.",
        rationale="Supports offline applicants.",
        expected_benefit="Improves accessibility.",
        safeguards_json=["Log paper forms into central portal with receipt"],
        risks_json=["Additional staff time"],
        status="draft",
    ))
    db.commit()
    ids = {
        "analysis_id": analysis.id,
        "f1_id": f1.id,
        "f2_id": f2.id,
    }
    db.close()
    return ids


class TestPhase6ReviewAndComparison:
    def test_full_review_workflow_permissions_and_history(self):
        ids = _setup_completed_analysis()
        admin_token = login_user("admin@test.com", "Admin1234!")
        analyst_token = login_user("analyst@test.com", "Pass1234!")
        reviewer_token = login_user("reviewer@test.com", "Pass1234!")

        f1_id, f2_id = ids["f1_id"], ids["f2_id"]

        # Reviewer cannot see unsubmitted draft findings
        assert client.get(f"/api/v1/findings/{f1_id}", headers={"Authorization": f"Bearer {reviewer_token}"}).status_code == 403

        # Analyst edits draft finding f1 and recommendation
        patch_f = client.patch(
            f"/api/v1/findings/{f1_id}",
            json={"title": "Potential income-documentation barrier (Edited)"},
            headers={"Authorization": f"Bearer {analyst_token}"},
        )
        assert patch_f.status_code == 200
        assert "Edited" in patch_f.json()["title"]

        # Analyst submits both findings for review
        assert client.post(f"/api/v1/findings/{f1_id}/submit-review", headers={"Authorization": f"Bearer {analyst_token}"}).status_code == 200
        assert client.post(f"/api/v1/findings/{f2_id}/submit-review", headers={"Authorization": f"Bearer {analyst_token}"}).status_code == 200

        # Reviewer sees both in queue
        q = client.get("/api/v1/reviews/queue", headers={"Authorization": f"Bearer {reviewer_token}"})
        assert q.status_code == 200
        assert len(q.json()) == 2

        # Analyst cannot approve/reject findings
        assert client.post(
            f"/api/v1/findings/{f1_id}/review",
            json={"decision": "approve"},
            headers={"Authorization": f"Bearer {analyst_token}"},
        ).status_code == 403

        # Rejecting without comment must fail validation (422)
        assert client.post(
            f"/api/v1/findings/{f2_id}/review",
            json={"decision": "reject", "comment": ""},
            headers={"Authorization": f"Bearer {reviewer_token}"},
        ).status_code == 422

        # Reviewer edits recommendation on pending f1, then approves f1
        edit_rec = client.patch(
            f"/api/v1/findings/{f1_id}/recommendation",
            json={"proposal": "Accept bank passbook or authorised revenue income certificate where permitted."},
            headers={"Authorization": f"Bearer {reviewer_token}"},
        )
        assert edit_rec.status_code == 200
        assert "revenue income certificate" in edit_rec.json()["recommendation"]["proposal"]

        assert client.post(
            f"/api/v1/findings/{f1_id}/review",
            json={"decision": "approve", "comment": "Verified against page 1 evidence."},
            headers={"Authorization": f"Bearer {reviewer_token}"},
        ).status_code == 200

        # Reviewer requests changes on f2 -> analyst edits -> resubmits -> reviewer rejects
        assert client.post(
            f"/api/v1/findings/{f2_id}/review",
            json={"decision": "request_changes", "comment": "Clarify rural vs urban portal mandate."},
            headers={"Authorization": f"Bearer {reviewer_token}"},
        ).status_code == 200
        assert client.post(f"/api/v1/findings/{f2_id}/submit-review", headers={"Authorization": f"Bearer {analyst_token}"}).status_code == 200
        assert client.post(
            f"/api/v1/findings/{f2_id}/review",
            json={"decision": "reject", "comment": "Offline centers already mandated in annexure."},
            headers={"Authorization": f"Bearer {reviewer_token}"},
        ).status_code == 200

        # Essential Test Case #11: Cannot approve an already rejected finding
        re_approve = client.post(
            f"/api/v1/findings/{f2_id}/review",
            json={"decision": "approve"},
            headers={"Authorization": f"Bearer {reviewer_token}"},
        )
        assert re_approve.status_code == 422

        # Review history preserves both decisions on f2
        hist = client.get(f"/api/v1/findings/{f2_id}/review-history", headers={"Authorization": f"Bearer {reviewer_token}"}).json()
        assert [h["decision"] for h in hist] == ["request_changes", "reject"]

        # Mark insufficient evidence endpoint works & audits
        assert client.post(
            f"/api/v1/findings/{f2_id}/mark-insufficient",
            headers={"Authorization": f"Bearer {analyst_token}"},
        ).status_code == 200

        # Audit logs (Admin only) record the whole trail
        logs = client.get("/api/v1/audit-logs", headers={"Authorization": f"Bearer {admin_token}"}).json()["items"]
        actions = {l["action"] for l in logs}
        assert {"finding_edited", "recommendation_edited", "finding_approved", "finding_rejected", "finding_marked_insufficient_evidence"}.issubset(actions)


class TestPhase7Reports:
    def test_draft_vs_reviewed_reports_and_pdf_contents(self):
        """Essential Test Case #12: Reviewed report contains ONLY approved findings."""
        ids = _setup_completed_analysis()
        analyst_token = login_user("analyst@test.com", "Pass1234!")
        reviewer_token = login_user("reviewer@test.com", "Pass1234!")

        analysis_id, f1_id, f2_id = ids["analysis_id"], ids["f1_id"], ids["f2_id"]

        # Submit both; approve f1, reject f2
        client.post(f"/api/v1/findings/{f1_id}/submit-review", headers={"Authorization": f"Bearer {analyst_token}"})
        client.post(f"/api/v1/findings/{f2_id}/submit-review", headers={"Authorization": f"Bearer {analyst_token}"})
        client.post(f"/api/v1/findings/{f1_id}/review", json={"decision": "approve", "comment": "Good"}, headers={"Authorization": f"Bearer {reviewer_token}"})
        client.post(f"/api/v1/findings/{f2_id}/review", json={"decision": "reject", "comment": "Not applicable"}, headers={"Authorization": f"Bearer {reviewer_token}"})

        # Analyst cannot generate a reviewed report (Section 13 RBAC)
        assert client.post(
            f"/api/v1/analyses/{analysis_id}/reports?report_mode=reviewed",
            headers={"Authorization": f"Bearer {analyst_token}"},
        ).status_code == 403

        # Analyst CAN generate a draft report
        draft_resp = client.post(
            f"/api/v1/analyses/{analysis_id}/reports?report_mode=draft",
            headers={"Authorization": f"Bearer {analyst_token}"},
        )
        assert draft_resp.status_code == 201
        assert draft_resp.json()["report_type"] == "draft"

        draft_pdf = client.get(
            f"/api/v1/reports/{draft_resp.json()['report_id']}/download",
            headers={"Authorization": f"Bearer {analyst_token}"},
        )
        assert draft_pdf.status_code == 200
        assert draft_pdf.content.startswith(b"%PDF")
        d_doc = pymupdf.open(stream=draft_pdf.content, filetype="pdf")
        d_text = "\n".join(p.get_text("text") for p in d_doc)
        d_doc.close()
        assert "UNREVIEWED AI ANALYSIS" in d_text
        assert "digital-only accessibility barrier" in d_text  # draft includes all findings

        # Reviewer generates a REVIEWED report -> contains ONLY approved f1, NOT rejected f2!
        rev_resp = client.post(
            f"/api/v1/analyses/{analysis_id}/reports?report_mode=reviewed",
            headers={"Authorization": f"Bearer {reviewer_token}"},
        )
        assert rev_resp.status_code == 201
        assert rev_resp.json()["report_type"] == "reviewed"

        rev_pdf = client.get(
            f"/api/v1/reports/{rev_resp.json()['report_id']}/download",
            headers={"Authorization": f"Bearer {reviewer_token}"},
        )
        assert rev_pdf.status_code == 200
        r_doc = pymupdf.open(stream=rev_pdf.content, filetype="pdf")
        r_text = " ".join(" ".join(p.get_text("text") for p in r_doc).split())
        r_doc.close()
        assert "REVIEWED POLICY ANALYSIS REPORT" in r_text
        assert "income-documentation barrier" in r_text
        assert "digital-only accessibility barrier" not in r_text  # Rejected finding excluded!
        assert "Page 1" in r_text
        assert "not been approved by any government authority" in r_text
