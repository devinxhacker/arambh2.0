import axios from 'axios'
import { useAuthStore } from '../store/authStore'

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

export const api = axios.create({
  baseURL: `${API_URL}/api`,
  headers: { 'Content-Type': 'application/json' },
})

// Request interceptor — add auth token
api.interceptors.request.use((config) => {
  const token = useAuthStore.getState().accessToken
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// Response interceptor — handle 401 / refresh
api.interceptors.response.use(
  (res) => res,
  async (error) => {
    const original = error.config
    if (error.response?.status === 401 && !original._retry) {
      original._retry = true
      const { refreshToken, setAuth, logout, user } = useAuthStore.getState()
      if (refreshToken) {
        try {
          const res = await axios.post(`${API_URL}/api/auth/refresh`, null, {
            params: { refresh_token: refreshToken }
          })
          const { access_token } = res.data
          setAuth(user!, access_token, refreshToken)
          original.headers.Authorization = `Bearer ${access_token}`
          return api(original)
        } catch {
          logout()
        }
      } else {
        logout()
      }
    }
    return Promise.reject(error)
  }
)

// Auth
export const authAPI = {
  register: (data: { name: string; email: string; password: string }) =>
    api.post('/auth/register', data),
  login: (email: string, password: string) => {
    const form = new URLSearchParams()
    form.append('username', email)
    form.append('password', password)
    return api.post('/auth/login', form, { headers: { 'Content-Type': 'application/x-www-form-urlencoded' } })
  },
  logout: () => api.post('/auth/logout'),
  me: () => api.get('/auth/me'),
}

// Chat
export const chatAPI = {
  getSessions: () => api.get('/chat/sessions'),
  getHistory: (sessionId: string) => api.get(`/chat/history/${sessionId}`),
  deleteSession: (sessionId: string) => api.delete(`/chat/session/${sessionId}`),
  feedback: (data: { session_id: string; message_index: number; was_helpful: boolean }) =>
    api.post('/chat/feedback', data),
}

// Colleges
export const collegesAPI = {
  list: (params?: { search?: string; college_type?: string; city?: string; skip?: number; limit?: number }) =>
    api.get('/colleges/', { params }),
  get: (id: string) => api.get(`/colleges/${id}`),
}

// Admin
export const adminAPI = {
  getStats: () => api.get('/analytics/stats'),
  getDashboard: () => api.get('/admin/dashboard'),
  getUsers: (skip = 0, limit = 100) => api.get('/admin/users', { params: { skip, limit } }),
  createUser: (data: { name: string; email: string; password: string; role: string; college_id?: string }) =>
    api.post('/admin/users', data),
  updateUser: (userId: string, data: { name: string; email: string; role: string; college_id?: string | null; is_active: boolean }) =>
    api.put(`/admin/users/${userId}`, data),
  updateUserRole: (userId: string, role: string) =>
    api.put(`/admin/users/${userId}/role`, { role }),
  deactivateUser: (userId: string) => api.delete(`/admin/users/${userId}`),
  getColleges: () => api.get('/admin/colleges'),
  createCollege: (data: { name: string; city: string; state: string; website?: string; type: string }) =>
    api.post('/admin/colleges', data),
  deleteCollege: (collegeId: string) => api.delete(`/admin/colleges/${collegeId}`),
  getCollegeAdminRequests: (status?: string) =>
    api.get('/admin/college-admin-requests', { params: status ? { status } : undefined }),
  decideCollegeAdminRequest: (requestId: string, decision: 'approve' | 'reject', admin_notes: string) =>
    api.post(`/admin/college-admin-requests/${requestId}/${decision}`, { admin_notes }),
  getApprovalQueue: (status?: string) =>
    api.get('/admin/approval-queue', { params: status ? { status } : undefined }),
  decideApproval: (approvalId: string, decision: 'approve' | 'reject', admin_notes: string) =>
    api.post(`/admin/approval-queue/${approvalId}/${decision}`, { admin_notes }),
  getCrawlerJobs: () => api.get('/admin/crawler/jobs'),
  startCrawl: (data: { url: string; college_id?: string; max_depth?: number; max_pages?: number }) =>
    api.post('/crawler/start', data),
  uploadDocument: (formData: FormData) =>
    api.post('/documents/upload', formData, { headers: { 'Content-Type': 'multipart/form-data' } }),
  getDocuments: () => api.get('/documents/'),
  reindexDocument: (documentId: string) => api.post(`/documents/${documentId}/reindex`),
  deleteDocument: (documentId: string) => api.delete(`/documents/${documentId}`),
  getKnowledgePoints: (offset?: string | null, collegeId?: string) =>
    api.get('/admin/knowledge', { params: { limit: 100, offset: offset || undefined, college_id: collegeId } }),
  updateKnowledgePoint: (pointId: string, text: string) =>
    api.put(`/admin/knowledge/points/${pointId}`, { text }),
  deleteKnowledgeSource: (source: { source_url?: string; source_file?: string }) =>
    api.delete('/admin/knowledge/sources', { params: source }),
}

export const collegeAdminAPI = {
  getDashboard: () => api.get('/college-admin/dashboard'),
  getSubmissions: (status?: string) =>
    api.get('/college-admin/submissions', { params: status ? { status } : undefined }),
  submitData: (formData: FormData) => api.post('/college-admin/upload-data', formData),
  updateSubmission: (submissionId: string, data: { title: string; description: string; url?: string }) =>
    api.put(`/college-admin/submissions/${submissionId}`, data),
  deleteSubmission: (submissionId: string) => api.delete(`/college-admin/submissions/${submissionId}`),
  getKnowledge: (offset?: string | null) =>
    api.get('/college-admin/knowledge', { params: { limit: 100, offset: offset || undefined } }),
}

export const userAPI = {
  requestCollegeAdmin: (data: { college_name: string; college_details: string }) =>
    api.post('/user/request-college-admin', data),
}

// Streaming chat
export function streamChat(
  payload: {
    message: string;
    session_id: string;
    language: string;
    college_filter?: string | null;
    enable_rag?: boolean;        // NEW
    enable_web_search?: boolean; // NEW
  },
  onToken: (token: string) => void,
  onSources: (sources: any[]) => void,
  onMetadata: (metadata: {
    language?: string
    used_web_search?: boolean
    web_search_status?: string
  }) => void,
  onDone: () => void,
  onError: (err: string) => void
) {
  const token = useAuthStore.getState().accessToken
  const url = `${API_URL}/api/chat/message`

  fetch(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify({ ...payload, stream: true }),
  }).then(async (res) => {
    if (!res.ok) {
      onError(`HTTP ${res.status}`)
      return
    }
    const reader = res.body!.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''
      for (const line of lines) {
        if (line.startsWith('data: ')) {
          const data = line.slice(6)
          if (data === '[DONE]') { onDone(); return }
          try {
            const parsed = JSON.parse(data)
            if (parsed.type === 'token') onToken(parsed.content)
            else if (parsed.type === 'sources') onSources(parsed.sources)
            else if (parsed.type === 'metadata') onMetadata(parsed)
            else if (parsed.type === 'agent_status') onToken(`\n\n⚙️ ${parsed.action}\n\n`)  // Stream status
            else if (parsed.error) onError(parsed.error)
          } catch {}
        }
      }
    }
    onDone()
  }).catch((err) => onError(err.message))
}
