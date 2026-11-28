// API service layer for PolicyBridge AI
import axios, { type AxiosInstance, type AxiosError } from 'axios'

const BASE_URL =
  import.meta.env.VITE_API_URL ??
  (import.meta.env.PROD ? '' : 'http://127.0.0.1:8000')

// Create axios instance
const apiClient: AxiosInstance = axios.create({
  baseURL: `${BASE_URL}/api/v1`,
  headers: { 'Content-Type': 'application/json' },
  timeout: 30000,
})

// Attach token to every request
apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem('pb_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  // When sending FormData, let the browser automatically set Content-Type with boundary
  if (config.data instanceof FormData) {
    delete config.headers['Content-Type']
  }
  return config
})

// Handle 401 globally — redirect to login (skip for login endpoint or if already on /login)
apiClient.interceptors.response.use(
  (response) => response,
  (error: AxiosError) => {
    const requestUrl = error.config?.url || ''
    if (error.response?.status === 401 && !requestUrl.includes('/auth/login')) {
      localStorage.removeItem('pb_token')
      localStorage.removeItem('pb_user')
      if (window.location.pathname !== '/login') {
        window.location.href = '/login'
      }
    }
    return Promise.reject(error)
  }
)

export default apiClient

// ---------------------------------------------------------------------------
// Auth
// ---------------------------------------------------------------------------
export const authApi = {
  login: (email: string, password: string) =>
    apiClient.post('/auth/login', { email, password }),
  logout: () => apiClient.post('/auth/logout'),
  me: () => apiClient.get('/auth/me'),
  changePassword: (current_password: string, new_password: string) =>
    apiClient.post('/auth/change-password', { current_password, new_password }),
}

// ---------------------------------------------------------------------------
// Users
// ---------------------------------------------------------------------------
export const usersApi = {
  list: (skip = 0, limit = 50) => apiClient.get('/users', { params: { skip, limit } }),
  create: (data: { name: string; email: string; password: string; role: string }) =>
    apiClient.post('/users', data),
  update: (userId: string, data: { name?: string; role?: string }) =>
    apiClient.patch(`/users/${userId}`, data),
  updateStatus: (userId: string, is_active: boolean) =>
    apiClient.patch(`/users/${userId}/status`, { is_active }),
}

// ---------------------------------------------------------------------------
// Documents
// ---------------------------------------------------------------------------
export const documentsApi = {
  upload: (formData: FormData) => apiClient.post('/documents', formData),
  list: (params?: {
    skip?: number; limit?: number; search?: string;
    domain?: string; jurisdiction?: string; status?: string
  }) => apiClient.get('/documents', { params }),
  get: (id: string) => apiClient.get(`/documents/${id}`),
  getPages: (id: string) => apiClient.get(`/documents/${id}/pages`),
  download: (id: string) => apiClient.get(`/documents/${id}/download`, { responseType: 'blob' }),
  reExtract: (id: string) => apiClient.post(`/documents/${id}/extract`),
  publish: (id: string) => apiClient.post<{ id: string; is_published: boolean; message: string }>(`/documents/${id}/publish`, {}),
  delete: (id: string) => apiClient.delete(`/documents/${id}`),
}

// ---------------------------------------------------------------------------
// Analysis
// ---------------------------------------------------------------------------
export const analysisApi = {
  start: (documentId: string) =>
    apiClient.post(`/documents/${documentId}/analysis`),
  get: (analysisId: string) => apiClient.get(`/analyses/${analysisId}`),
  status: (analysisId: string) => apiClient.get(`/analyses/${analysisId}/status`),
  publish: (analysisId: string) => apiClient.post<{ id: string; is_published: boolean; message: string }>(`/analyses/${analysisId}/publish`, {}),
  requirements: (analysisId: string) => apiClient.get(`/analyses/${analysisId}/requirements`),
  findings: (analysisId: string) => apiClient.get(`/analyses/${analysisId}/findings`),
}

// ---------------------------------------------------------------------------
// Findings
// ---------------------------------------------------------------------------
export const findingsApi = {
  list: (params?: {
    skip?: number; limit?: number; category?: string;
    confidence?: string; review_status?: string; document_id?: string
  }) => apiClient.get('/findings', { params }),
  get: (id: string) => apiClient.get(`/findings/${id}`),
  update: (id: string, data: { title?: string; explanation?: string; impact_text?: string; confidence_label?: string }) =>
    apiClient.patch(`/findings/${id}`, data),
  updateRecommendation: (id: string, data: {
    proposal?: string
    rationale?: string
    expected_benefit?: string
    policy_objective_preserved?: string
    safeguards_json?: string[]
    risks_json?: string[]
  }) => apiClient.patch(`/findings/${id}/recommendation`, data),
  markInsufficientEvidence: (id: string) => apiClient.post(`/findings/${id}/mark-insufficient`),
  submitForReview: (id: string) => apiClient.post(`/findings/${id}/submit-review`),
  requestRegeneration: (id: string) => apiClient.post(`/findings/${id}/regenerate`),
  evidence: (id: string) => apiClient.get(`/findings/${id}/evidence`),
}

// ---------------------------------------------------------------------------
// Reviews
// ---------------------------------------------------------------------------
export const reviewsApi = {
  queue: () => apiClient.get('/reviews/queue'),
  submit: (findingId: string, decision: string, comment?: string) =>
    apiClient.post(`/findings/${findingId}/review`, { decision, comment }),
  history: (findingId: string) => apiClient.get(`/findings/${findingId}/review-history`),
}

// ---------------------------------------------------------------------------
// Reports
// ---------------------------------------------------------------------------
export const reportsApi = {
  generate: (analysisId: string, reportMode?: 'draft' | 'reviewed') =>
    apiClient.post(`/analyses/${analysisId}/reports`, null, {
      params: reportMode ? { report_mode: reportMode } : undefined,
    }),
  list: () => apiClient.get('/reports'),
  get: (id: string) => apiClient.get(`/reports/${id}`),
  download: (id: string) =>
    apiClient.get(`/reports/${id}/download`, { responseType: 'blob' }),
}

// ---------------------------------------------------------------------------
// Dashboard
// ---------------------------------------------------------------------------
export const dashboardApi = {
  stats: () => apiClient.get('/dashboard/stats'),
  adminStats: () => apiClient.get('/dashboard/admin-stats'),
  analystStats: () => apiClient.get('/dashboard/analyst-stats'),
  reviewerStats: () => apiClient.get('/dashboard/reviewer-stats'),
}

// ---------------------------------------------------------------------------
// Audit
// ---------------------------------------------------------------------------
export const auditApi = {
  list: (params?: { skip?: number; limit?: number; action?: string; entity_type?: string }) =>
    apiClient.get('/audit-logs', { params }),
}

// ---------------------------------------------------------------------------
// Public Citizen Portal & Feedback
// ---------------------------------------------------------------------------
export const publicApi = {
  listPolicies: (params?: { q?: string; category?: string }) =>
    apiClient.get('/public/policies', { params }),
  submitFeedback: (data: {
    document_id?: string
    scheme_name: string
    category: string
    location?: string
    description: string
  }) => apiClient.post('/public/feedback', data),
  listFeedback: (params?: { status?: string }) =>
    apiClient.get('/public/feedback', { params }),
  updateFeedbackStatus: (id: string, status: 'new' | 'reviewed' | 'addressed') =>
    apiClient.patch(`/public/feedback/${id}`, { status }),
}
