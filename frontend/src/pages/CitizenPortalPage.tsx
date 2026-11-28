import { useState, type FormEvent } from 'react'
import { useQuery, useMutation } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import {
  CheckCircle2,
  Search,
  MessageSquarePlus,
  BookOpen,
  ShieldCheck,
  ArrowLeft,
  AlertCircle,
  MapPin,
  FileText,
  Sparkles,
} from 'lucide-react'
import { publicApi } from '../services/api'
import { LoadingState, ErrorAlert } from '../components/common/States'
import { PwaInstallButton } from '../components/common/PwaInstallButton'
import type { PublicPolicyGuide } from '../types'

const CATEGORY_LABELS: Record<string, string> = {
  documentation: 'Documentation',
  eligibility: 'Eligibility',
  procedural: 'Procedural',
  information: 'Information Gap',
  accessibility: 'Accessibility',
  coordination: 'Coordination',
  other: 'Other Barrier',
}

const CATEGORY_COLORS: Record<string, string> = {
  documentation: 'bg-slate-100 text-slate-700',
  eligibility: 'bg-red-50 text-red-700 border border-red-200',
  procedural: 'bg-orange-50 text-orange-700 border border-orange-200',
  information: 'bg-blue-50 text-blue-700 border border-blue-200',
  accessibility: 'bg-purple-50 text-purple-700 border border-purple-200',
  coordination: 'bg-teal-50 text-teal-700 border border-teal-200',
  other: 'bg-slate-100 text-slate-700',
}

export function CitizenPortalPage() {
  const [activeTab, setActiveTab] = useState<'guides' | 'report'>('guides')
  const [searchQuery, setSearchQuery] = useState('')
  const [categoryFilter, setCategoryFilter] = useState('')

  // Feedback form state
  const [selectedDocId, setSelectedDocId] = useState('')
  const [schemeName, setSchemeName] = useState('')
  const [category, setCategory] = useState('documentation')
  const [location, setLocation] = useState('')
  const [description, setDescription] = useState('')
  const [submittedRef, setSubmittedRef] = useState<string | null>(null)
  const [formError, setFormError] = useState<string | null>(null)

  const { data, isLoading, isError, refetch } = useQuery<{
    total_policies: number
    total_approved_guides: number
    policies: PublicPolicyGuide[]
  }>({
    queryKey: ['public-policies', searchQuery, categoryFilter],
    queryFn: async () =>
      (
        await publicApi.listPolicies({
          q: searchQuery || undefined,
          category: categoryFilter || undefined,
        })
      ).data,
  })

  const feedbackMutation = useMutation({
    mutationFn: (payload: {
      document_id?: string
      scheme_name: string
      category: string
      location?: string
      description: string
    }) => publicApi.submitFeedback(payload),
    onSuccess: (res) => {
      setSubmittedRef(res.data.id)
      setFormError(null)
      setSchemeName('')
      setLocation('')
      setDescription('')
      setSelectedDocId('')
    },
    onError: (err: unknown) => {
      const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail
      setFormError(detail || 'Could not submit your report. Please check your entries and try again.')
    },
  })

  const handleFeedbackSubmit = (e: FormEvent) => {
    e.preventDefault()
    setFormError(null)
    setSubmittedRef(null)

    if (!schemeName.trim() || schemeName.trim().length < 2) {
      setFormError('Please enter the name of the government scheme or policy.')
      return
    }
    if (!description.trim() || description.trim().length < 10) {
      setFormError('Please describe the barrier you faced (at least 10 characters).')
      return
    }

    feedbackMutation.mutate({
      document_id: selectedDocId || undefined,
      scheme_name: schemeName.trim(),
      category,
      location: location.trim() || undefined,
      description: description.trim(),
    })
  }

  const policies = data?.policies || []

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col">
      {/* Top Header */}
      <header className="bg-navy-900 text-white border-b border-navy-800">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div className="flex items-center gap-3">
            <img
              src="/logo.png"
              alt="PolicyBridge AI Logo"
              className="w-11 h-11 object-contain rounded bg-white/10 p-0.5 shrink-0"
            />
            <div>
              <div className="text-lg font-bold tracking-tight">PolicyBridge AI — Citizen Portal</div>
              <div className="text-xs text-teal-300">
                Smarter Policies. Stronger India. · Expert-Verified Public Policy Insights
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2 self-start sm:self-auto">
            <PwaInstallButton variant="compact" />
            <Link
              to="/login"
              className="inline-flex items-center gap-2 px-3.5 py-2 text-xs font-medium bg-navy-800 hover:bg-navy-700 text-slate-200 rounded-md border border-navy-700 transition-colors"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              Official Staff Sign-In
            </Link>
          </div>
        </div>
      </header>

      {/* Hero Banner */}
      <section className="bg-white border-b border-slate-200">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-8">
          <div className="max-w-3xl space-y-2">
            <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-emerald-50 text-emerald-800 text-xs font-medium border border-emerald-200">
              <ShieldCheck className="w-3.5 h-3.5" />
              Only Expert-Reviewed & Approved Findings Published Here
            </div>
            <h1 className="text-2xl sm:text-3xl font-bold text-navy-900">
              Understand Policy Rules & Report Real-World Hurdles
            </h1>
            <p className="text-sm text-slate-600 leading-relaxed">
              Explore plain-language administrative barrier findings and approved simplification
              recommendations verified by human experts, or report a difficulty you experienced when
              accessing a government service.
            </p>
          </div>

          {/* Navigation Tabs */}
          <div className="mt-6 grid grid-cols-1 sm:flex sm:flex-wrap gap-2">
            <button
              type="button"
              onClick={() => setActiveTab('guides')}
              className={`inline-flex items-center justify-center gap-2 px-4 py-2.5 text-sm font-medium rounded-md transition-colors ${
                activeTab === 'guides'
                  ? 'bg-navy-800 text-white shadow-xs'
                  : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
              }`}
            >
              <BookOpen className="w-4 h-4" />
              Approved Policy Guides
              {data && (
                <span className="ml-1 px-1.5 py-0.5 text-[11px] rounded-full bg-white/20">
                  {data.total_policies}
                </span>
              )}
            </button>
            <button
              type="button"
              onClick={() => setActiveTab('report')}
              className={`inline-flex items-center justify-center gap-2 px-4 py-2.5 text-sm font-medium rounded-md transition-colors ${
                activeTab === 'report'
                  ? 'bg-teal-700 text-white shadow-xs'
                  : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
              }`}
            >
              <MessageSquarePlus className="w-4 h-4" />
              Report an Administrative Barrier
            </button>
          </div>
        </div>
      </section>

      {/* Main Content */}
      <main className="flex-1 max-w-6xl w-full mx-auto px-4 sm:px-6 py-8">
        {activeTab === 'guides' ? (
          <div className="space-y-6">
            {/* Search & Filter */}
            <div className="card p-4 flex flex-col sm:flex-row gap-3">
              <div className="relative flex-1">
                <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search schemes, departments, or barrier keywords..."
                  className="w-full pl-9 pr-3 py-2 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-teal-600"
                />
              </div>
              <select
                value={categoryFilter}
                onChange={(e) => setCategoryFilter(e.target.value)}
                aria-label="Filter by barrier category"
                className="px-3 py-2 text-sm border border-slate-300 rounded-md bg-white focus:outline-none focus:ring-2 focus:ring-teal-600"
              >
                <option value="">All Barrier Categories</option>
                {Object.entries(CATEGORY_LABELS).map(([k, label]) => (
                  <option key={k} value={k}>
                    {label}
                  </option>
                ))}
              </select>
            </div>

            {isLoading ? (
              <LoadingState message="Loading expert-approved policy guides..." />
            ) : isError ? (
              <ErrorAlert
                message="Unable to load public policy guides right now."
                onRetry={() => refetch()}
              />
            ) : policies.length === 0 ? (
              <div className="card p-10 text-center space-y-3">
                <FileText className="w-10 h-10 text-slate-300 mx-auto" />
                <h2 className="text-base font-semibold text-navy-900">
                  No matching expert-approved guides yet
                </h2>
                <p className="text-sm text-slate-500 max-w-md mx-auto">
                  Only findings that have been reviewed and approved by an Expert Reviewer appear
                  here. If you faced a hurdle with a scheme, you can report it directly.
                </p>
                <button
                  type="button"
                  onClick={() => setActiveTab('report')}
                  className="inline-flex items-center gap-2 px-4 py-2 bg-teal-700 hover:bg-teal-800 text-white text-sm font-medium rounded-md"
                >
                  <MessageSquarePlus className="w-4 h-4" />
                  Report a Barrier
                </button>
              </div>
            ) : (
              <div className="space-y-6">
                {policies.map((policy) => (
                  <article key={policy.id} className="card overflow-hidden">
                    <div className="px-6 py-4 bg-slate-50 border-b border-slate-200 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
                      <div>
                        <h2 className="text-lg font-bold text-navy-900">{policy.title}</h2>
                        <p className="text-xs text-slate-600 mt-0.5">
                          {policy.department || 'Government Policy'} ·{' '}
                          <span className="capitalize">{policy.jurisdiction}</span>
                          {policy.state_region ? ` (${policy.state_region})` : ''}
                        </p>
                      </div>
                      <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-emerald-100 text-emerald-800 text-xs font-medium self-start">
                        <CheckCircle2 className="w-3.5 h-3.5" />
                        {policy.approved_findings.length > 0
                          ? `${policy.approved_findings.length} Expert-Approved ${policy.approved_findings.length === 1 ? 'Insight' : 'Insights'}`
                          : 'Official Policy Published'}
                      </span>
                    </div>

                    <div className="divide-y divide-slate-200">
                      {policy.approved_findings.length === 0 ? (
                        <div className="p-6 text-sm text-slate-600 space-y-2.5 bg-white">
                          <div className="flex items-center gap-2 text-xs font-semibold text-teal-800">
                            <Sparkles className="w-4 h-4 text-teal-600" />
                            Official Government Scheme
                          </div>
                          <p className="text-xs text-slate-600">
                            This policy is published and active for citizen assistance. Detailed barrier assessments and simplification insights are currently in progress.
                          </p>
                          <button
                            type="button"
                            onClick={() => {
                              setSelectedDocId(policy.id)
                              setSchemeName(policy.title)
                              setActiveTab('report')
                            }}
                            className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-teal-50 hover:bg-teal-100 text-teal-800 border border-teal-200 rounded text-xs font-medium transition-colors"
                          >
                            <MessageSquarePlus className="w-3.5 h-3.5" />
                            Report a barrier or experience for this scheme
                          </button>
                        </div>
                      ) : (
                        policy.approved_findings.map((finding) => (
                        <div key={finding.id} className="p-6 space-y-4">
                          <div className="flex flex-wrap items-center gap-2">
                            <span
                              className={`text-xs font-medium px-2.5 py-0.5 rounded-full ${
                                CATEGORY_COLORS[finding.category] || 'bg-slate-100 text-slate-700'
                              }`}
                            >
                              {CATEGORY_LABELS[finding.category] || finding.category}
                            </span>
                            <h3 className="text-base font-semibold text-navy-900">
                              {finding.title}
                            </h3>
                          </div>

                          <p className="text-sm text-slate-700 leading-relaxed">
                            {finding.explanation}
                          </p>

                          {finding.affected_groups.length > 0 && (
                            <div className="text-xs text-slate-600">
                              <span className="font-semibold text-slate-700">Who this affects: </span>
                              {finding.affected_groups.map((g) => g.group).join(', ')}
                            </div>
                          )}

                          {finding.recommendation && (
                            <div className="bg-teal-50/70 border border-teal-200 rounded-md p-4 space-y-1">
                              <div className="flex items-center gap-1.5 text-xs font-semibold text-teal-900">
                                <Sparkles className="w-3.5 h-3.5 text-teal-700" />
                                Approved Simplification Recommendation
                              </div>
                              <p className="text-sm text-teal-950">
                                {finding.recommendation.proposal}
                              </p>
                              {finding.recommendation.expected_benefit && (
                                <p className="text-xs text-teal-800">
                                  Expected benefit: {finding.recommendation.expected_benefit}
                                </p>
                              )}
                            </div>
                          )}

                          {finding.evidence.length > 0 && (
                            <div className="text-xs text-slate-500 bg-slate-50 rounded p-3 border border-slate-200 break-words">
                              <span className="font-semibold text-slate-600">
                                Official Document Reference (Page {finding.evidence[0].page_number}):{' '}
                              </span>
                              “{finding.evidence[0].quote}”
                            </div>
                          )}
                        </div>
                      ))
                    )}
                    </div>
                  </article>
                ))}
              </div>
            )}
          </div>
        ) : (
          /* Citizen Barrier Reporting Form */
          <div className="max-w-2xl mx-auto">
            <div className="card p-6 sm:p-8 space-y-6">
              <div>
                <h2 className="text-xl font-bold text-navy-900">
                  Report an Administrative Barrier
                </h2>
                <p className="text-sm text-slate-600 mt-1">
                  Tell Policy Analysts about confusing rules, redundant paperwork, or accessibility
                  issues you experienced when applying for a public service. No account is required.
                </p>
              </div>

              {submittedRef && (
                <div
                  className="bg-emerald-50 border border-emerald-200 rounded-md p-4 flex items-start gap-3 text-sm text-emerald-900"
                  role="status"
                >
                  <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0 mt-0.5" />
                  <div>
                    <p className="font-semibold">Barrier report submitted successfully</p>
                    <p className="text-xs text-emerald-800 mt-1">
                      Reference ID: <code className="font-mono">{submittedRef}</code> · Policy
                      Analysts can review this report to prioritize future policy simplifications.
                    </p>
                  </div>
                </div>
              )}

              {formError && (
                <div
                  className="bg-red-50 border border-red-200 rounded-md p-3 flex items-start gap-2.5 text-sm text-red-800"
                  role="alert"
                >
                  <AlertCircle className="w-4 h-4 text-red-600 shrink-0 mt-0.5" />
                  <span>{formError}</span>
                </div>
              )}

              <form onSubmit={handleFeedbackSubmit} className="space-y-4">
                {policies.length > 0 && (
                  <div>
                    <label
                      htmlFor="linked-policy"
                      className="block text-sm font-medium text-slate-700 mb-1"
                    >
                      Related Policy (Optional)
                    </label>
                    <select
                      id="linked-policy"
                      value={selectedDocId}
                      onChange={(e) => {
                        const id = e.target.value
                        setSelectedDocId(id)
                        const matched = policies.find((p) => p.id === id)
                        if (matched) setSchemeName(matched.title)
                      }}
                      className="w-full px-3 py-2 text-sm border border-slate-300 rounded-md bg-white focus:outline-none focus:ring-2 focus:ring-teal-600"
                    >
                      <option value="">— Select an audited scheme or type below —</option>
                      {policies.map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.title}
                        </option>
                      ))}
                    </select>
                  </div>
                )}

                <div>
                  <label
                    htmlFor="scheme-name"
                    className="block text-sm font-medium text-slate-700 mb-1"
                  >
                    Government Scheme or Service Name *
                  </label>
                  <input
                    id="scheme-name"
                    type="text"
                    required
                    value={schemeName}
                    onChange={(e) => setSchemeName(e.target.value)}
                    placeholder="e.g., PM Awas Yojana, State Pension Scheme, Ration Card Portal"
                    className="w-full px-3 py-2 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-teal-600"
                  />
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div>
                    <label
                      htmlFor="barrier-category"
                      className="block text-sm font-medium text-slate-700 mb-1"
                    >
                      Type of Hurdle *
                    </label>
                    <select
                      id="barrier-category"
                      value={category}
                      onChange={(e) => setCategory(e.target.value)}
                      className="w-full px-3 py-2 text-sm border border-slate-300 rounded-md bg-white focus:outline-none focus:ring-2 focus:ring-teal-600"
                    >
                      {Object.entries(CATEGORY_LABELS).map(([k, label]) => (
                        <option key={k} value={k}>
                          {label}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label
                      htmlFor="location"
                      className="block text-sm font-medium text-slate-700 mb-1"
                    >
                      State / District (Optional)
                    </label>
                    <div className="relative">
                      <MapPin className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                      <input
                        id="location"
                        type="text"
                        value={location}
                        onChange={(e) => setLocation(e.target.value)}
                        placeholder="e.g., Pune, Maharashtra"
                        className="w-full pl-9 pr-3 py-2 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-teal-600"
                      />
                    </div>
                  </div>
                </div>

                <div>
                  <label
                    htmlFor="description"
                    className="block text-sm font-medium text-slate-700 mb-1"
                  >
                    Describe the Barrier You Faced *
                  </label>
                  <textarea
                    id="description"
                    rows={4}
                    required
                    value={description}
                    onChange={(e) => setDescription(e.target.value)}
                    placeholder="Explain what document, step, or rule made it difficult to access the service..."
                    className="w-full px-3 py-2 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-teal-600"
                  />
                  <p className="text-xs text-slate-400 mt-1">
                    Do not include sensitive personal information such as Aadhaar, PAN, or bank
                    account numbers.
                  </p>
                </div>

                <button
                  type="submit"
                  disabled={feedbackMutation.isPending}
                  className="w-full py-2.5 px-4 bg-teal-700 hover:bg-teal-800 disabled:opacity-60 text-white text-sm font-medium rounded-md transition-colors"
                >
                  {feedbackMutation.isPending ? 'Submitting...' : 'Submit Barrier Report'}
                </button>
              </form>
            </div>
          </div>
        )}
      </main>

      <footer className="bg-white border-t border-slate-200 py-4 px-4 sm:px-6 text-center text-xs text-slate-500">
        PolicyBridge AI · Public Citizen Portal · Informational guides reflect expert-reviewed
        findings and do not replace official government notifications.
      </footer>
    </div>
  )
}
