import { useState, type FormEvent, type ChangeEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { Upload, FileText, AlertCircle, CheckCircle2, Info } from 'lucide-react'
import { documentsApi } from '../services/api'

const POLICY_DOMAINS = [
  'Social Welfare',
  'Housing Assistance',
  'Employment & Labour',
  'Healthcare',
  'Education',
  'Agriculture & Rural Development',
  'Financial Inclusion',
  'Disability & Accessibility',
  'Other',
]

export function NewAnalysisPage() {
  const navigate = useNavigate()

  const [title, setTitle] = useState('')
  const [department, setDepartment] = useState('')
  const [jurisdiction, setJurisdiction] = useState('central')
  const [stateRegion, setStateRegion] = useState('')
  const [domain, setDomain] = useState('Social Welfare')
  const [documentType, setDocumentType] = useState('scheme_guideline')
  const [publicationDate, setPublicationDate] = useState('')
  const [effectiveDate, setEffectiveDate] = useState('')
  const [sourceUrl, setSourceUrl] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const [confirmedDisclaimer, setConfirmedDisclaimer] = useState(false)

  const [error, setError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)

  const handleFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    setError(null)
    const selected = e.target.files?.[0]
    if (!selected) {
      setFile(null)
      return
    }
    if (!selected.name.toLowerCase().endsWith('.pdf')) {
      setError('Only PDF files (.pdf) are accepted.')
      setFile(null)
      return
    }
    if (selected.size > 50 * 1024 * 1024) {
      setError('File size exceeds the 50 MB limit.')
      setFile(null)
      return
    }
    setFile(selected)
  }

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault()
    setError(null)

    if (!title.trim()) {
      setError('Policy title is required.')
      return
    }
    if (!file) {
      setError('Please select a policy PDF file to upload.')
      return
    }
    if (!confirmedDisclaimer) {
      setError('Please acknowledge that AI-generated analysis is preliminary and requires human review.')
      return
    }

    const formData = new FormData()
    formData.append('file', file)
    formData.append('title', title.trim())
    if (department.trim()) formData.append('department', department.trim())
    formData.append('jurisdiction', jurisdiction)
    if (stateRegion.trim()) formData.append('state_region', stateRegion.trim())
    if (domain) formData.append('domain', domain)
    formData.append('document_type', documentType)
    if (publicationDate) formData.append('publication_date', publicationDate)
    if (effectiveDate) formData.append('effective_date', effectiveDate)
    if (sourceUrl.trim()) formData.append('source_url', sourceUrl.trim())

    setIsSubmitting(true)
    try {
      const res = await documentsApi.upload(formData)
      if (res.data.latest_analysis_id) {
        navigate(`/analyses/${res.data.latest_analysis_id}`)
      } else {
        navigate(`/documents/${res.data.id}`)
      }
    } catch (err: unknown) {
      let msg = 'Failed to upload policy document. Please verify the file and try again.'
      const axiosErr = err as {
        message?: string
        response?: {
          status?: number
          data?: { detail?: string | Array<{ loc?: string[]; msg?: string }> }
        }
      }
      const detail = axiosErr.response?.data?.detail
      if (typeof detail === 'string') {
        msg = detail
      } else if (Array.isArray(detail)) {
        msg = detail.map((d) => d.msg || JSON.stringify(d)).join('; ')
      } else if (axiosErr.response?.status === 413) {
        msg = 'File size is too large for the server to process.'
      } else if (axiosErr.message) {
        msg = `${msg} (${axiosErr.message})`
      }
      setError(msg)
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-navy-900">New Policy Analysis</h1>
        <p className="text-sm text-slate-600 mt-1">
          Upload an official government policy PDF and record its metadata. You will preview the extracted page text before running AI analysis.
        </p>
      </div>

      <div className="bg-blue-50 border border-blue-200 rounded-lg p-4 flex items-start gap-3 text-sm text-blue-900">
        <Info className="w-5 h-5 text-blue-600 shrink-0 mt-0.5" />
        <div>
          <p className="font-medium">Two-step workflow</p>
          <p className="text-xs text-blue-800 mt-0.5">
            Uploading extracts text page-by-page so you can inspect extraction quality and warnings first. Expensive AI analysis starts only when you explicitly confirm on the document preview screen.
          </p>
        </div>
      </div>

      {error && (
        <div className="bg-red-50 border border-red-200 rounded-md p-3.5 flex items-start gap-2.5 text-sm text-red-800" role="alert">
          <AlertCircle className="w-4 h-4 text-red-600 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      <form onSubmit={handleSubmit} className="card p-6 sm:p-8 space-y-6">
        {/* Title & Department */}
        <div className="grid grid-cols-1 gap-5">
          <div>
            <label htmlFor="title" className="block text-sm font-medium text-slate-700 mb-1.5">
              Policy Title <span className="text-red-600">*</span>
            </label>
            <input
              id="title"
              type="text"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., Urban Housing Assistance Scheme Guidelines 2025"
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-teal-600"
            />
          </div>

          <div>
            <label htmlFor="department" className="block text-sm font-medium text-slate-700 mb-1.5">
              Department / Issuing Authority
            </label>
            <input
              id="department"
              type="text"
              value={department}
              onChange={(e) => setDepartment(e.target.value)}
              placeholder="e.g., Ministry of Housing and Urban Affairs (optional if unknown)"
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-teal-600"
            />
          </div>
        </div>

        {/* Jurisdiction & Region */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
          <div>
            <label htmlFor="jurisdiction" className="block text-sm font-medium text-slate-700 mb-1.5">
              Jurisdiction
            </label>
            <select
              id="jurisdiction"
              value={jurisdiction}
              onChange={(e) => setJurisdiction(e.target.value)}
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-md bg-white focus:outline-none focus:ring-2 focus:ring-teal-600"
            >
              <option value="central">Central</option>
              <option value="state">State</option>
              <option value="district">District</option>
              <option value="other">Other</option>
            </select>
          </div>

          <div>
            <label htmlFor="stateRegion" className="block text-sm font-medium text-slate-700 mb-1.5">
              State or Region (when relevant)
            </label>
            <input
              id="stateRegion"
              type="text"
              value={stateRegion}
              onChange={(e) => setStateRegion(e.target.value)}
              placeholder="e.g., Maharashtra, Karnataka, National"
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-teal-600"
            />
          </div>
        </div>

        {/* Domain & Document Type */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
          <div>
            <label htmlFor="domain" className="block text-sm font-medium text-slate-700 mb-1.5">
              Policy Domain
            </label>
            <select
              id="domain"
              value={domain}
              onChange={(e) => setDomain(e.target.value)}
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-md bg-white focus:outline-none focus:ring-2 focus:ring-teal-600"
            >
              {POLICY_DOMAINS.map((d) => (
                <option key={d} value={d}>{d}</option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="documentType" className="block text-sm font-medium text-slate-700 mb-1.5">
              Document Type
            </label>
            <select
              id="documentType"
              value={documentType}
              onChange={(e) => setDocumentType(e.target.value)}
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-md bg-white focus:outline-none focus:ring-2 focus:ring-teal-600"
            >
              <option value="act">Act</option>
              <option value="rules">Rules</option>
              <option value="scheme_guideline">Scheme Guideline</option>
              <option value="circular">Circular</option>
              <option value="notification">Notification</option>
              <option value="other">Other</option>
            </select>
          </div>
        </div>

        {/* Dates */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
          <div>
            <label htmlFor="publicationDate" className="block text-sm font-medium text-slate-700 mb-1.5">
              Publication Date (optional)
            </label>
            <input
              id="publicationDate"
              type="date"
              value={publicationDate}
              onChange={(e) => setPublicationDate(e.target.value)}
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-teal-600"
            />
          </div>

          <div>
            <label htmlFor="effectiveDate" className="block text-sm font-medium text-slate-700 mb-1.5">
              Effective Date (optional)
            </label>
            <input
              id="effectiveDate"
              type="date"
              value={effectiveDate}
              onChange={(e) => setEffectiveDate(e.target.value)}
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-teal-600"
            />
          </div>
        </div>

        {/* Source URL */}
        <div>
          <label htmlFor="sourceUrl" className="block text-sm font-medium text-slate-700 mb-1.5">
            Official Source URL (optional)
          </label>
          <input
            id="sourceUrl"
            type="url"
            value={sourceUrl}
            onChange={(e) => setSourceUrl(e.target.value)}
            placeholder="https://..."
            className="w-full px-3 py-2 text-sm border border-slate-300 rounded-md focus:outline-none focus:ring-2 focus:ring-teal-600"
          />
        </div>

        {/* File Upload */}
        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1.5">
            Policy PDF Upload <span className="text-red-600">*</span>
          </label>
          <label
            htmlFor="pdf-upload"
            className={`mt-1 flex flex-col items-center justify-center px-6 py-8 border-2 border-dashed rounded-lg cursor-pointer transition-colors ${
              file ? 'border-teal-500 bg-teal-50/40' : 'border-slate-300 hover:border-navy-600 bg-slate-50/50'
            }`}
          >
            {file ? (
              <div className="flex items-center gap-3 text-teal-800">
                <CheckCircle2 className="w-6 h-6 text-teal-600 shrink-0" />
                <div className="text-left">
                  <p className="text-sm font-medium">{file.name}</p>
                  <p className="text-xs text-slate-500">
                    {(file.size / 1024 / 1024).toFixed(2)} MB — Click to choose a different PDF
                  </p>
                </div>
              </div>
            ) : (
              <>
                <Upload className="w-8 h-8 text-slate-400 mb-2" />
                <p className="text-sm font-medium text-slate-700">Click to select a PDF document</p>
                <p className="text-xs text-slate-500 mt-1">PDF only, up to 50 MB. Stored privately.</p>
              </>
            )}
            <input
              id="pdf-upload"
              type="file"
              accept=".pdf,application/pdf"
              onChange={handleFileChange}
              className="sr-only"
            />
          </label>
        </div>

        {/* Confirmation Checkbox */}
        <div className="bg-amber-50 border border-amber-200 rounded-md p-4">
          <label className="flex items-start gap-3 cursor-pointer text-sm text-amber-900">
            <input
              type="checkbox"
              checked={confirmedDisclaimer}
              onChange={(e) => setConfirmedDisclaimer(e.target.checked)}
              className="mt-1 rounded border-amber-400 text-navy-800 focus:ring-navy-800"
            />
            <span>
              I confirm this document is an official or test policy file without citizens&apos; sensitive personal data, and understand that AI analysis results are preliminary and require expert human review.
            </span>
          </label>
        </div>

        <div className="flex items-center justify-end gap-3 pt-2 border-t border-slate-200">
          <button
            type="button"
            onClick={() => navigate('/documents')}
            className="px-4 py-2 text-sm font-medium text-slate-700 bg-white border border-slate-300 rounded-md hover:bg-slate-50"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={isSubmitting}
            className="inline-flex items-center gap-2 px-5 py-2.5 bg-navy-800 hover:bg-navy-900 disabled:opacity-60 text-white text-sm font-medium rounded-md transition-colors"
          >
            <FileText className="w-4 h-4" />
            {isSubmitting ? 'Uploading & Extracting...' : 'Upload & Preview Text'}
          </button>
        </div>
      </form>
    </div>
  )
}
