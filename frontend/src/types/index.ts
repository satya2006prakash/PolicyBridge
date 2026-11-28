// PolicyBridge AI — TypeScript type definitions

export type UserRole = 'admin' | 'analyst' | 'reviewer'

export interface User {
  id: string
  name: string
  email: string
  role: UserRole
  is_active: boolean
  created_at: string
}

export interface AuthState {
  token: string | null
  user: User | null
  isAuthenticated: boolean
}

// ---------------------------------------------------------------------------
// Documents
// ---------------------------------------------------------------------------

export type ProcessingStatus = 'uploaded' | 'extracting' | 'extracted' | 'indexing' | 'ready' | 'failed'
export type Jurisdiction = 'central' | 'state' | 'district' | 'other'
export type DocumentType = 'act' | 'rules' | 'scheme_guideline' | 'circular' | 'notification' | 'other'

export interface PolicyDocument {
  id: string
  title: string
  department?: string
  jurisdiction: Jurisdiction
  state_region?: string
  domain?: string
  document_type: DocumentType
  publication_date?: string
  effective_date?: string
  source_url?: string
  file_name: string
  file_size_bytes?: number
  total_pages?: number
  is_published?: boolean
  latest_analysis_id?: string
  processing_status: ProcessingStatus
  extraction_warnings?: string[]
  uploaded_by: string
  uploader?: { id: string; name: string; email: string; role: string }
  created_at: string
  updated_at: string
}

export interface DocumentPage {
  id: string
  page_number: number
  extracted_text?: string
  extraction_quality: 'normal' | 'low' | 'empty' | 'needs_ocr'
  extraction_warning?: string
  char_count: number
  extraction_method: string
}

// ---------------------------------------------------------------------------
// Analysis
// ---------------------------------------------------------------------------

export type AnalysisStatus =
  | 'pending' | 'extracting_requirements' | 'indexing'
  | 'assessing_barriers' | 'generating_recommendations'
  | 'validating' | 'completed' | 'failed'

export interface Analysis {
  id: string
  document_id: string
  status: AnalysisStatus
  stage_details?: { stage: string; [key: string]: unknown }
  error_message?: string
  created_at: string
  completed_at?: string
}

export interface PolicyRequirement {
  id: string
  document_id: string
  title: string
  requirement_text: string
  requirement_type: string
  mandatory_status: string
  page_number?: number
  section_reference?: string
  evidence_quote?: string
  extraction_status: string
}

// ---------------------------------------------------------------------------
// Findings
// ---------------------------------------------------------------------------

export type BarrierCategory =
  | 'documentation' | 'eligibility' | 'procedural'
  | 'information' | 'accessibility' | 'coordination' | 'none'

export type ConfidenceLabel = 'low' | 'medium' | 'high'
export type EvidenceStatus = 'verified' | 'unverified' | 'insufficient'
export type ReviewStatus =
  | 'draft' | 'pending_review' | 'approved' | 'rejected' | 'changes_requested'

export interface AffectedGroup {
  group: string
  reasoning: string
  basis: string
}

export interface EvidenceReference {
  id: string
  document_id: string
  page_number: number
  quote: string
  section_reference?: string
  verification_status: string
}

export interface Recommendation {
  id: string
  proposal: string
  rationale?: string
  expected_benefit?: string
  affected_groups?: string[]
  policy_objective_preserved?: string
  safeguards_json?: string[]
  risks_json?: string[]
  evidence_limitations?: string
  status: string
}

export interface BarrierFinding {
  id: string
  requirement_id: string
  analysis_id?: string
  category: BarrierCategory
  title: string
  explanation: string
  affected_groups_json?: AffectedGroup[]
  impact_text?: string
  policy_objective?: string
  uncertainties?: string[]
  confidence_score?: number
  confidence_label: ConfidenceLabel
  confidence_explanation?: string
  evidence_status: EvidenceStatus
  review_status: ReviewStatus
  schema_version: string
  created_by: string
  created_at: string
  updated_at: string
  evidence_references: EvidenceReference[]
  recommendation?: Recommendation
  requirement?: PolicyRequirement
}

// ---------------------------------------------------------------------------
// Reviews
// ---------------------------------------------------------------------------

export interface Review {
  id: string
  finding_id: string
  reviewer_id: string
  reviewer?: { id: string; name: string; role: string }
  decision: 'approve' | 'reject' | 'request_changes'
  comment?: string
  previous_status?: string
  created_at: string
}

// ---------------------------------------------------------------------------
// Reports
// ---------------------------------------------------------------------------

export interface Report {
  id: string
  analysis_id: string
  report_type: 'draft' | 'reviewed'
  finding_count: number
  approved_finding_count: number
  generated_by: string
  generator?: { id: string; name: string }
  created_at: string
}

// ---------------------------------------------------------------------------
// Dashboard
// ---------------------------------------------------------------------------

export interface DashboardStats {
  total_documents: number
  analyses_completed: number
  potential_barriers_identified: number
  findings_awaiting_review: number
  approved_recommendations: number
  recent_analyses: Array<{
    id: string
    document_id: string
    document_title: string
    status: AnalysisStatus
    created_at: string
    completed_at?: string
  }>
}

export interface AdminDashboardStats {
  total_users: number
  total_analysts: number
  total_reviewers: number
  total_admins: number
  total_documents: number
  total_analyses: number
  analyses_completed: number
  pending_reviews: number
  approved_findings: number
  rejected_findings: number
  changes_requested: number
  draft_findings: number
  total_findings: number
  recent_analyses: Array<{
    id: string
    document_title: string
    uploader_name: string
    status: AnalysisStatus
    created_at: string
    completed_at?: string
  }>
  recent_users: Array<{
    id: string
    name: string
    email: string
    role: UserRole
    is_active: boolean
    created_at: string
  }>
}

export interface AnalystDashboardStats {
  my_documents: number
  total_analyses: number
  completed_analyses: number
  barriers_identified: number
  draft_findings: number
  submitted_for_review: number
  approved_findings: number
  rejected_findings: number
  changes_requested: number
  recent_analyses: Array<{
    id: string
    document_id: string
    document_title: string
    status: AnalysisStatus
    created_at: string
    completed_at?: string
  }>
}

export interface ReviewerDashboardStats {
  pending_reviews: number
  approved_findings: number
  rejected_findings: number
  changes_requested: number
  my_reviews_total: number
  my_approved: number
  my_rejected: number
  my_changes: number
  review_queue: Array<{
    id: string
    title: string
    category: BarrierCategory
    confidence_label: ConfidenceLabel
    document_title: string
    created_at: string
  }>
}

// ---------------------------------------------------------------------------
// Audit
// ---------------------------------------------------------------------------

export interface AuditLog {
  id: string
  user_id?: string
  user_name?: string
  action: string
  entity_type?: string
  entity_id?: string
  metadata_json?: Record<string, unknown>
  created_at: string
}

// ---------------------------------------------------------------------------
// Public Citizen Portal & Feedback
// ---------------------------------------------------------------------------

export interface PublicApprovedFinding {
  id: string
  category: BarrierCategory
  title: string
  explanation: string
  impact_text?: string
  affected_groups: AffectedGroup[]
  recommendation?: {
    proposal: string
    expected_benefit?: string
  }
  evidence: Array<{
    page_number: number
    quote: string
    section_reference?: string
  }>
}

export interface PublicPolicyGuide {
  id: string
  title: string
  department?: string
  jurisdiction: Jurisdiction
  state_region?: string
  domain?: string
  document_type: DocumentType
  approved_findings: PublicApprovedFinding[]
}

export interface CitizenFeedbackItem {
  id: string
  document_id?: string
  scheme_name: string
  category: string
  location?: string
  description: string
  status: 'new' | 'reviewed' | 'addressed'
  created_at: string
}
