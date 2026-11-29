import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowLeft, Check, X } from 'lucide-react'
import { useAuth } from '../hooks/useAuth'

export default function AdminCollegeAdminRequestsPage() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const [requests, setRequests] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [selectedRequest, setSelectedRequest] = useState<string | null>(null)
  const [action, setAction] = useState<'approve' | 'reject'>('approve')
  const [notes, setNotes] = useState('')

  useEffect(() => {
    if (user?.role !== 'admin') {
      navigate('/chat')
      return
    }

    const fetchRequests = async () => {
      try {
        const response = await fetch('/api/admin/college-admin-requests', {
          headers: { Authorization: `Bearer ${localStorage.getItem('token')}` },
        })
        if (!response.ok) throw new Error('Failed to fetch requests')
        const data = await response.json()
        setRequests(data.requests || [])
      } catch (error) {
        console.error(error)
      } finally {
        setLoading(false)
      }
    }

    fetchRequests()
  }, [user, navigate])

  const handleAction = async () => {
    if (!selectedRequest) return

    try {
      const endpoint = action === 'approve' ? 'approve' : 'reject'
      const response = await fetch(`/api/admin/college-admin-requests/${selectedRequest}/${endpoint}`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${localStorage.getItem('token')}`,
        },
        body: JSON.stringify({ notes }),
      })
      if (response.ok) {
        setRequests(requests.map(r =>
          r.id === selectedRequest
            ? { ...r, status: action === 'approve' ? 'approved' : 'rejected' }
            : r
        ))
        setSelectedRequest(null)
        setNotes('')
      }
    } catch (error) {
      console.error(error)
    }
  }

  if (loading) return <div className="flex items-center justify-center h-screen">Loading...</div>

  const pendingRequests = requests.filter(r => r.status === 'pending')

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
        {pendingRequests.length === 0 ? (
          <div className="bg-white border border-slate-200 rounded-lg p-8 text-center">
            <p className="text-slate-600">No pending requests</p>
          </div>
        ) : (
          <div className="space-y-4">
            {pendingRequests.map(request => (
              <div key={request.id} className="bg-white border border-slate-200 rounded-lg p-6">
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
                <div className="flex gap-2">
                  <button
                    onClick={() => {
                      setSelectedRequest(request.id)
                      setAction('approve')
                    }}
                    className="flex items-center gap-2 px-4 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700 transition-colors text-sm font-medium"
                  >
                    <Check className="w-4 h-4" />
                    Approve
                  </button>
                  <button
                    onClick={() => {
                      setSelectedRequest(request.id)
                      setAction('reject')
                    }}
                    className="flex items-center gap-2 px-4 py-2 bg-red-600 text-white rounded-lg hover:bg-red-700 transition-colors text-sm font-medium"
                  >
                    <X className="w-4 h-4" />
                    Reject
                  </button>
                </div>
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
                  className={`flex-1 px-4 py-2 text-white rounded-lg transition-colors ${
                    action === 'approve'
                      ? 'bg-green-600 hover:bg-green-700'
                      : 'bg-red-600 hover:bg-red-700'
                  }`}
                >
                  {action === 'approve' ? 'Approve' : 'Reject'}
                </button>
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  )
}
