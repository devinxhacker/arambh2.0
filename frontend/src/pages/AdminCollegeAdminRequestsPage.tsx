import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowLeft, Check, X } from 'lucide-react'
import { useAuth } from '../hooks/useAuth'
import { adminAPI } from '../services/api'

export default function AdminCollegeAdminRequestsPage() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const [requests, setRequests] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [selectedRequest, setSelectedRequest] = useState<string | null>(null)
  const [action, setAction] = useState<'approve' | 'reject'>('approve')
  const [notes, setNotes] = useState('')
  const [filter, setFilter] = useState<'pending' | 'all'>('pending')
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (user?.role !== 'admin' && user?.role !== 'superadmin') {
      navigate('/chat', { replace: true })
      return
    }

    const fetchRequests = async () => {
      try {
        const { data } = await adminAPI.getCollegeAdminRequests()
        setRequests(data.requests || [])
      } catch (error) {
        console.error(error)
        setError('College admin requests could not be loaded.')
      } finally {
        setLoading(false)
      }
    }

    fetchRequests()
  }, [user, navigate])

  const handleAction = async () => {
    if (!selectedRequest) return
    setSaving(true)
    setError('')
    try {
      await adminAPI.decideCollegeAdminRequest(selectedRequest, action, notes)
      setRequests(requests.map(r =>
        (r.id || r._id) === selectedRequest
          ? { ...r, status: action === 'approve' ? 'approved' : 'rejected' }
          : r
      ))
      setSelectedRequest(null)
      setNotes('')
    } catch (requestError: any) {
      console.error(requestError)
      setError(requestError.response?.data?.detail || 'The request could not be processed.')
    } finally {
      setSaving(false)
    }
  }

  if (loading) return <div className="flex items-center justify-center h-screen">Loading...</div>

  const displayedRequests = filter === 'pending'
    ? requests.filter(r => r.status === 'pending')
    : requests

  return (
    <div className="min-h-screen bg-slate-50">
      {/* Header */}
      <header className="bg-white border-b border-slate-200 px-6 py-4">
        <div className="max-w-7xl mx-auto flex items-center gap-4">
          <button
            onClick={() => navigate('/admin/dashboard')}
            className="p-2 hover:bg-slate-100 rounded-lg transition-colors"
          >
            <ArrowLeft className="w-5 h-5 text-slate-600" />
          </button>
          <div>
            <h1 className="text-2xl font-bold text-slate-900">College Admin Requests</h1>
            <p className="text-sm text-slate-500 mt-1">Review and approve college admin role requests</p>
          </div>
        </div>
      </header>

      {/* Content */}
      <main className="max-w-7xl mx-auto px-6 py-8">
        {error && <div role="alert" className="mb-5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">{error}</div>}
        <div className="mb-5 flex gap-2">
          {(['pending', 'all'] as const).map(value => (
            <button key={value} onClick={() => setFilter(value)} className={`rounded-lg px-4 py-2 text-sm font-medium ${filter === value ? 'bg-primary-700 text-white' : 'border border-slate-200 bg-white text-slate-600'}`}>
              {value === 'pending' ? 'Pending' : 'All requests'}
            </button>
          ))}
        </div>
        {displayedRequests.length === 0 ? (
          <div className="bg-white border border-slate-200 rounded-lg p-8 text-center">
            <p className="text-slate-600">{filter === 'pending' ? 'No pending requests' : 'No requests have been submitted'}</p>
          </div>
        ) : (
          <div className="space-y-4">
            {displayedRequests.map(request => (
                <div key={request.id || request._id} className="bg-white border border-slate-200 rounded-lg p-6">
                <div className="flex items-start justify-between mb-4">
                  <div>
                    <h3 className="font-semibold text-slate-900">{request.user_email}</h3>
                    <p className="text-sm text-slate-600 mt-1">Requesting: {request.college_name}</p>
                  </div>
                  <span className="inline-block px-3 py-1 bg-yellow-100 text-yellow-700 rounded-full text-xs font-semibold">
                    {request.status}
                  </span>
                </div>
                <p className="text-sm text-slate-600 mb-4">{request.college_details}</p>
                {request.status === 'pending' && <div className="flex gap-2">
                  <button
                    onClick={() => {
                      setSelectedRequest(request.id || request._id)
                      setAction('approve')
                    }}
                    className="flex items-center gap-2 px-4 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700 transition-colors text-sm font-medium"
                  >
                    <Check className="w-4 h-4" />
                    Approve
                  </button>
                  <button
                    onClick={() => {
                      setSelectedRequest(request.id || request._id)
                      setAction('reject')
                    }}
                    className="flex items-center gap-2 px-4 py-2 bg-red-600 text-white rounded-lg hover:bg-red-700 transition-colors text-sm font-medium"
                  >
                    <X className="w-4 h-4" />
                    Reject
                  </button>
                </div>}
              </div>
            ))}
          </div>
        )}

        {/* Action Modal */}
        {selectedRequest && (
          <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center p-4 z-50">
            <div className="bg-white rounded-lg p-6 max-w-md w-full">
              <h2 className="text-xl font-bold text-slate-900 mb-4">
                {action === 'approve' ? 'Approve Request' : 'Reject Request'}
              </h2>
              <div className="mb-4">
                <label className="block text-sm font-medium text-slate-700 mb-2">Notes (optional)</label>
                <textarea
                  value={notes}
                  onChange={e => setNotes(e.target.value)}
                  placeholder="Add notes for the user..."
                  rows={4}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
                />
              </div>
              <div className="flex gap-3">
                <button
                  onClick={() => setSelectedRequest(null)}
                  className="flex-1 px-4 py-2 border border-slate-300 text-slate-700 rounded-lg hover:bg-slate-50 transition-colors"
                >
                  Cancel
                </button>
                <button
                  onClick={handleAction}
                  disabled={saving}
                  className={`flex-1 px-4 py-2 text-white rounded-lg transition-colors ${
                    action === 'approve'
                      ? 'bg-green-600 hover:bg-green-700'
                      : 'bg-red-600 hover:bg-red-700'
                  }`}
                >
                  {saving ? 'Saving…' : action === 'approve' ? 'Approve' : 'Reject'}
                </button>
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  )
}
