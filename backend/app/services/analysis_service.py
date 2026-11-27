"""
PolicyBridge AI — Analysis orchestration service
Runs the full pipeline:
chunk -> index (ChromaDB) -> extract requirements -> assess barriers ->
generate recommendations -> validate schema & evidence -> persist.
"""
import logging
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional

from sqlalchemy.orm import Session

from app.models.models import (
    PolicyDocument, DocumentPage, DocumentChunk, Analysis,
    PolicyRequirement, BarrierFinding, EvidenceReference, Recommendation,
)
from app.services.chunking_service import chunk_pages
from app.services.embedding_service import (
    index_chunks, retrieve_evidence, EmbeddingProvider
)
from app.services.llm_service import (
    call_llm_json, LLMNotConfiguredError, LLMProvider
)
from app.services.validation_service import (
    validate_requirements, validate_barrier_assessment, validate_recommendation,
    verify_evidence_quote, verify_page_exists, RequirementItem,
)
from app.prompts.prompts import (
    SYSTEM_PROMPT_BASE, REQUIREMENT_EXTRACTION_PROMPT,
    BARRIER_ASSESSMENT_PROMPT, RECOMMENDATION_PROMPT,
)

logger = logging.getLogger(__name__)

PAGES_PER_BATCH = 8


def _update_analysis_status(
    db: Session,
    analysis: Analysis,
    status: str,
    stage_details: Optional[dict] = None,
    error: Optional[str] = None,
) -> None:
    analysis.status = status
    if stage_details is not None:
        analysis.stage_details = stage_details
    if error is not None:
        analysis.error_message = error
    if status in ("completed", "failed"):
        analysis.completed_at = datetime.now(timezone.utc)
    db.commit()


def run_full_analysis(
    analysis_id: str,
    db: Session,
    llm_provider: Optional[LLMProvider] = None,
    embedding_provider: Optional[EmbeddingProvider] = None,
) -> None:
    """
    Execute the complete AI & RAG analysis pipeline for an analysis record.
    Provider instances may be injected for testing; otherwise uses configured Gemini providers.
    """
    analysis = db.query(Analysis).filter(Analysis.id == analysis_id).first()
    if not analysis:
        logger.error(f"Analysis {analysis_id} not found")
        return

    document = db.query(PolicyDocument).filter(PolicyDocument.id == analysis.document_id).first()
    if not document:
        _update_analysis_status(db, analysis, "failed", error="Document not found")
        return

    pages = (
        db.query(DocumentPage)
        .filter(DocumentPage.document_id == document.id)
        .order_by(DocumentPage.page_number)
        .all()
    )
    if not pages:
        _update_analysis_status(
            db, analysis, "failed",
            error="No extracted pages found. Please run extraction first.",
        )
        return

    pages_data: List[Dict[str, Any]] = [
        {
            "page_number": p.page_number,
            "text": p.extracted_text or "",
            "extraction_quality": p.extraction_quality,
        }
        for p in pages
    ]

    usable_pages = [
        p for p in pages_data
        if p["text"].strip() and p["extraction_quality"] not in ("empty", "needs_ocr")
    ]
    if not usable_pages:
        _update_analysis_status(
            db, analysis, "failed",
            error="No extractable text found in any page (document may be scanned/image-only requiring OCR).",
        )
        return

    # -----------------------------------------------------------------------
    # Stage 1: Chunking and vector indexing (ChromaDB)
    # -----------------------------------------------------------------------
    _update_analysis_status(
        db, analysis, "indexing",
        stage_details={"stage": "Chunking and embedding document into vector store"},
    )
    logger.info(f"Analysis {analysis_id}: chunking and indexing")

    try:
        chunks = chunk_pages(pages_data)
        vector_ids = index_chunks(document.id, chunks, embedding_provider=embedding_provider)

        db.query(DocumentChunk).filter(DocumentChunk.document_id == document.id).delete()
        for i, chunk in enumerate(chunks):
            db.add(DocumentChunk(
                document_id=document.id,
                page_number=chunk["page_number"],
                chunk_index=chunk["chunk_index"],
                section_heading=chunk.get("section_heading"),
                chunk_text=chunk["chunk_text"],
                vector_id=vector_ids[i] if i < len(vector_ids) else None,
            ))
        db.commit()
        logger.info(f"Analysis {analysis_id}: indexed {len(chunks)} chunks")
    except LLMNotConfiguredError as e:
        _update_analysis_status(db, analysis, "failed", error=str(e))
        return
    except Exception as e:
        logger.error(f"Analysis {analysis_id}: indexing failed: {e}")
        _update_analysis_status(db, analysis, "failed", error=f"Indexing failed: {str(e)}")
        return

    # -----------------------------------------------------------------------
    # Stage 2: Structured requirement extraction (all usable pages in batches)
    # -----------------------------------------------------------------------
    _update_analysis_status(
        db, analysis, "extracting_requirements",
        stage_details={"stage": "Extracting structured policy requirements"},
    )
    logger.info(f"Analysis {analysis_id}: extracting requirements")

    extracted_items: List[RequirementItem] = []
    validation_errors: List[str] = []

    try:
        for batch_start in range(0, len(usable_pages), PAGES_PER_BATCH):
            batch = usable_pages[batch_start:batch_start + PAGES_PER_BATCH]
            page_texts = "\n\n".join(
                f"=== PAGE {p['page_number']} ===\n{p['text']}"
                for p in batch
            )
            prompt = REQUIREMENT_EXTRACTION_PROMPT.format(
                system_base=SYSTEM_PROMPT_BASE,
                document_title=document.title,
                page_texts=page_texts,
            )
            raw_requirements = call_llm_json(prompt, provider=llm_provider)
            validated_reqs, req_error = validate_requirements(raw_requirements)
            if validated_reqs and validated_reqs.requirements:
                extracted_items.extend(validated_reqs.requirements)
            elif req_error:
                validation_errors.append(req_error)

        if not extracted_items:
            detail = "; ".join(validation_errors) if validation_errors else "No requirements extracted from document"
            _update_analysis_status(db, analysis, "failed", error=detail)
            return

        # Clear any prior requirements for this analysis
        db.query(PolicyRequirement).filter(PolicyRequirement.analysis_id == analysis_id).delete()
        db.commit()

        db_requirements: List[tuple[PolicyRequirement, RequirementItem]] = []
        for req in extracted_items:
            page_valid = verify_page_exists(req.page_number, pages_data)
            quote_verified = (
                page_valid
                and bool(req.evidence_quote)
                and verify_evidence_quote(req.evidence_quote, req.page_number, pages_data)
            )
            ext_status = (
                "verified"
                if (quote_verified and req.extraction_confidence == "high")
                else ("needs_review" if page_valid else "uncertain")
            )

            db_req = PolicyRequirement(
                document_id=document.id,
                analysis_id=analysis_id,
                title=req.requirement_title,
                requirement_text=req.requirement_text,
                requirement_type=req.requirement_type,
                mandatory_status=req.mandatory_status,
                page_number=req.page_number if page_valid else None,
                section_reference=req.section_reference,
                evidence_quote=req.evidence_quote,
                extraction_status=ext_status,
            )
            db.add(db_req)
            db_requirements.append((db_req, req))

        db.commit()
        logger.info(f"Analysis {analysis_id}: extracted {len(db_requirements)} requirements")
    except LLMNotConfiguredError as e:
        _update_analysis_status(db, analysis, "failed", error=str(e))
        return
    except Exception as e:
        logger.error(f"Analysis {analysis_id}: requirement extraction failed: {e}")
        _update_analysis_status(db, analysis, "failed", error=f"Requirement extraction failed: {str(e)}")
        return

    # -----------------------------------------------------------------------
    # Stage 3: Barrier assessment with document-scoped RAG evidence
    # -----------------------------------------------------------------------
    _update_analysis_status(
        db, analysis, "assessing_barriers",
        stage_details={"stage": "Assessing potential barriers against 6-category framework"},
    )
    logger.info(f"Analysis {analysis_id}: barrier assessment")

    assessed_pairs: List[tuple[PolicyRequirement, RequirementItem, BarrierFinding, Any]] = []
    findings_created = 0

    for db_req, req in db_requirements:
        try:
            retrieved = retrieve_evidence(
                query=req.requirement_text,
                document_id=document.id,
                n_results=5,
                embedding_provider=embedding_provider,
            )
            evidence_text = (
                "\n\n".join(f"[Page {c['page_number']}] {c['text'][:600]}" for c in retrieved)
                if retrieved
                else "No supporting passages retrieved."
            )

            barrier_prompt = BARRIER_ASSESSMENT_PROMPT.format(
                system_base=SYSTEM_PROMPT_BASE,
                document_title=document.title,
                requirement_title=req.requirement_title,
                requirement_text=req.requirement_text,
                requirement_type=req.requirement_type,
                page_number=req.page_number or "unknown",
                evidence_quote=req.evidence_quote or "Not available",
                retrieved_evidence=evidence_text,
            )
            raw_barrier = call_llm_json(barrier_prompt, provider=llm_provider)
            validated_barrier, barrier_error = validate_barrier_assessment(raw_barrier)

            if not validated_barrier:
                logger.warning(f"Barrier assessment validation failed for req {db_req.id}: {barrier_error}")
                finding = BarrierFinding(
                    requirement_id=db_req.id,
                    analysis_id=analysis_id,
                    category="none",
                    title=f"Unverified assessment: {db_req.title}",
                    explanation=f"AI output failed schema validation and was flagged as unverified ({barrier_error}).",
                    confidence_label="low",
                    evidence_status="unverified",
                    review_status="draft",
                    created_by=analysis.initiated_by,
                )
                db.add(finding)
                db.commit()
                findings_created += 1
                continue

            finding = BarrierFinding(
                requirement_id=db_req.id,
                analysis_id=analysis_id,
                category=validated_barrier.barrier_category,
                title=validated_barrier.finding_title,
                explanation=validated_barrier.explanation,
                affected_groups_json=[g.model_dump() for g in validated_barrier.potentially_affected_groups],
                impact_text=validated_barrier.potential_impact,
                policy_objective=validated_barrier.policy_objective,
                uncertainties=validated_barrier.uncertainties,
                confidence_score=validated_barrier.confidence.score,
                confidence_label=validated_barrier.confidence.label,
                confidence_explanation=validated_barrier.confidence.explanation,
                evidence_status="unverified",
                review_status="draft",
                created_by=analysis.initiated_by,
            )
            db.add(finding)
            db.flush()

            # Store retrieved evidence passages (verify each against pages_data)
            for chunk in retrieved[:3]:
                c_page = chunk.get("page_number")
                c_text = chunk.get("text") or ""
                is_chunk_verified = (
                    c_page is not None
                    and verify_page_exists(c_page, pages_data)
                    and verify_evidence_quote(c_text[:250], c_page, pages_data)
                )
                if c_page is not None and c_text.strip():
                    db.add(EvidenceReference(
                        finding_id=finding.id,
                        document_id=document.id,
                        page_number=int(c_page),
                        quote=c_text[:500],
                        section_reference=chunk.get("section_heading"),
                        verification_status="verified" if is_chunk_verified else "failed",
                    ))

            db.commit()
            findings_created += 1
            assessed_pairs.append((db_req, req, finding, validated_barrier))

        except LLMNotConfiguredError as e:
            _update_analysis_status(db, analysis, "failed", error=str(e))
            return
        except Exception as e:
            logger.error(f"Error assessing requirement {db_req.id}: {e}")
            continue

    # -----------------------------------------------------------------------
    # Stage 4: Alternative recommendations & safeguards
    # -----------------------------------------------------------------------
    _update_analysis_status(
        db, analysis, "generating_recommendations",
        stage_details={"stage": "Generating alternative proposals and verification safeguards"},
    )
    logger.info(f"Analysis {analysis_id}: generating recommendations")

    for db_req, req, finding, validated_barrier in assessed_pairs:
        if validated_barrier.barrier_identified and validated_barrier.barrier_category != "none":
            _generate_recommendation(
                db, document, validated_barrier, finding, db_req, llm_provider=llm_provider
            )

    # -----------------------------------------------------------------------
    # Stage 5: Evidence validation & final status verification
    # -----------------------------------------------------------------------
    _update_analysis_status(
        db, analysis, "validating",
        stage_details={"stage": "Verifying citations against extracted document pages"},
    )
    logger.info(f"Analysis {analysis_id}: validating evidence")

    for db_req, req, finding, validated_barrier in assessed_pairs:
        if not validated_barrier.evidence_sufficient:
            finding.evidence_status = "insufficient"
            continue

        req_quote_ok = (
            verify_page_exists(req.page_number, pages_data)
            and verify_evidence_quote(req.evidence_quote, req.page_number, pages_data)
        )
        has_verified_ref = any(
            ev.verification_status == "verified" for ev in finding.evidence_references
        )

        if req_quote_ok or (has_verified_ref and verify_page_exists(req.page_number, pages_data)):
            finding.evidence_status = "verified"
        elif not finding.evidence_references and not req.evidence_quote:
            finding.evidence_status = "insufficient"
        else:
            finding.evidence_status = "unverified"

    db.commit()

    # -----------------------------------------------------------------------
    # Stage 6: Complete
    # -----------------------------------------------------------------------
    _update_analysis_status(
        db, analysis, "completed",
        stage_details={
            "stage": "Analysis complete",
            "requirements_extracted": len(db_requirements),
            "findings_created": findings_created,
        },
    )

    document.processing_status = "ready"
    db.commit()
    logger.info(f"Analysis {analysis_id}: complete. {findings_created} findings created.")


def _generate_recommendation(
    db: Session,
    document: PolicyDocument,
    validated_barrier,
    finding: BarrierFinding,
    req: PolicyRequirement,
    llm_provider: Optional[LLMProvider] = None,
) -> None:
    """Generate a recommendation with safeguards and risks for a confirmed barrier finding."""
    try:
        rec_prompt = RECOMMENDATION_PROMPT.format(
            system_base=SYSTEM_PROMPT_BASE,
            document_title=document.title,
            finding_title=validated_barrier.finding_title,
            barrier_category=validated_barrier.barrier_category,
            explanation=validated_barrier.explanation,
            requirement_text=req.requirement_text,
            policy_objective=validated_barrier.policy_objective or "Not specified",
            affected_groups=", ".join(g.group for g in validated_barrier.potentially_affected_groups),
        )
        raw_rec = call_llm_json(rec_prompt, provider=llm_provider)
        validated_rec, rec_error = validate_recommendation(raw_rec)

        if validated_rec:
            db.add(Recommendation(
                finding_id=finding.id,
                proposal=validated_rec.proposal,
                rationale=validated_rec.rationale,
                expected_benefit=validated_rec.expected_benefit,
                affected_groups=validated_rec.affected_groups,
                policy_objective_preserved=validated_rec.policy_objective_preserved,
                safeguards_json=validated_rec.verification_safeguards,
                risks_json=validated_rec.risks,
                evidence_limitations=validated_rec.evidence_limitations,
                status="draft",
            ))
            db.commit()
        else:
            logger.warning(f"Recommendation validation failed for finding {finding.id}: {rec_error}")
    except Exception as e:
        logger.error(f"Recommendation generation failed for finding {finding.id}: {e}")
