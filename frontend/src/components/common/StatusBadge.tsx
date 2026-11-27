import { CheckCircle2, Clock, AlertTriangle, XCircle, FileText, ShieldAlert } from 'lucide-react'

interface StatusBadgeProps {
  status: string
  type?: 'review' | 'evidence' | 'processing' | 'confidence' | 'category'
}

const REVIEW_MAP: Record<string, { label: string; cls: string }> = {
  draft: { label: 'Draft', cls: 'badge-draft' },
  pending_review: { label: 'Pending Review', cls: 'badge-pending' },
  approved: { label: 'Approved', cls: 'badge-approved' },
  rejected: { label: 'Rejected', cls: 'badge-rejected' },
  changes_requested: { label: 'Changes Requested', cls: 'badge-changes' },
}

const EVIDENCE_MAP: Record<string, { label: string; cls: string }> = {
  verified: { label: 'Evidence Verified', cls: 'badge-verified' },
  unverified: { label: 'Unverified', cls: 'badge-unverified' },
  insufficient: { label: 'Insufficient Evidence', cls: 'badge-insufficient' },
  pending: { label: 'Pending Check', cls: 'badge-draft' },
  failed: { label: 'Verification Failed', cls: 'badge-rejected' },
}

const PROCESSING_MAP: Record<string, { label: string; cls: string }> = {
  uploaded: { label: 'Uploaded', cls: 'badge-draft' },
  extracting: { label: 'Extracting', cls: 'badge-pending' },
  extracted: { label: 'Extracted', cls: 'badge-pending' },
  indexing: { label: 'Indexing', cls: 'badge-pending' },
  ready: { label: 'Ready', cls: 'badge-approved' },
  failed: { label: 'Failed', cls: 'badge-rejected' },
  pending: { label: 'Pending', cls: 'badge-draft' },
  extracting_requirements: { label: 'Extracting Requirements', cls: 'badge-pending' },
  assessing_barriers: { label: 'Assessing Barriers', cls: 'badge-pending' },
  generating_recommendations: { label: 'Generating Proposals', cls: 'badge-pending' },
  validating: { label: 'Validating', cls: 'badge-pending' },
  completed: { label: 'Completed', cls: 'badge-approved' },
}

const CONFIDENCE_MAP: Record<string, { label: string; cls: string }> = {
  high: { label: 'High Confidence (Indicative)', cls: 'badge-approved' },
  medium: { label: 'Medium Confidence (Indicative)', cls: 'badge-unverified' },
  low: { label: 'Low Confidence (Indicative)', cls: 'badge-rejected' },
}

const CATEGORY_MAP: Record<string, { label: string; cls: string }> = {
  documentation: { label: 'Documentation', cls: 'bg-indigo-50 text-indigo-800 border border-indigo-200 inline-flex items-center px-2 py-0.5 rounded text-xs font-medium' },
  eligibility: { label: 'Eligibility', cls: 'bg-purple-50 text-purple-800 border border-purple-200 inline-flex items-center px-2 py-0.5 rounded text-xs font-medium' },
  procedural: { label: 'Procedural', cls: 'bg-amber-50 text-amber-800 border border-amber-200 inline-flex items-center px-2 py-0.5 rounded text-xs font-medium' },
  information: { label: 'Information', cls: 'bg-sky-50 text-sky-800 border border-sky-200 inline-flex items-center px-2 py-0.5 rounded text-xs font-medium' },
  accessibility: { label: 'Accessibility', cls: 'bg-rose-50 text-rose-800 border border-rose-200 inline-flex items-center px-2 py-0.5 rounded text-xs font-medium' },
  coordination: { label: 'Coordination', cls: 'bg-teal-50 text-teal-800 border border-teal-200 inline-flex items-center px-2 py-0.5 rounded text-xs font-medium' },
  none: { label: 'No Barrier Identified', cls: 'badge-draft' },
}

export function StatusBadge({ status, type = 'review' }: StatusBadgeProps) {
  const maps = {
    review: REVIEW_MAP,
    evidence: EVIDENCE_MAP,
    processing: PROCESSING_MAP,
    confidence: CONFIDENCE_MAP,
    category: CATEGORY_MAP,
  }
  const entry = maps[type][status] || {
    label: status.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase()),
    cls: 'badge-draft',
  }

  return (
    <span className={entry.cls}>
      {status === 'approved' || status === 'verified' || status === 'completed' || status === 'ready' ? (
        <CheckCircle2 className="w-3 h-3 mr-1 shrink-0" />
      ) : status === 'rejected' || status === 'failed' || status === 'insufficient' ? (
        <XCircle className="w-3 h-3 mr-1 shrink-0" />
      ) : status === 'pending_review' || status === 'extracting' || status === 'indexing' || status === 'assessing_barriers' ? (
        <Clock className="w-3 h-3 mr-1 shrink-0" />
      ) : status === 'unverified' || status === 'changes_requested' ? (
        <AlertTriangle className="w-3 h-3 mr-1 shrink-0" />
      ) : type === 'category' ? (
        <ShieldAlert className="w-3 h-3 mr-1 shrink-0" />
      ) : (
        <FileText className="w-3 h-3 mr-1 shrink-0" />
      )}
      {entry.label}
    </span>
  )
}
