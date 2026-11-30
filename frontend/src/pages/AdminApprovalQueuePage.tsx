import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowLeft, Check, X, FileText, Globe } from 'lucide-react'
import { useAuth } from '../hooks/useAuth'
import { adminAPI } from '../services/api'

export default function AdminApprovalQueuePage() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const [items, setItems] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [selectedItem, setSelectedItem] = useState<string | null>(null)
  const [action, setAction] = useState<'approve' | 'reject'>('approve')
  const [notes, setNotes] = useState('')
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (user?.role !== 'admin' && user?.role !== 'superadmin') {
      navigate('/chat', { replace: true })
      return
    }

    const fetchQueue = async () => {
      try {
        const { data } = await adminAPI.getApprovalQueue()
        setItems(data.approvals || [])
      } catch (error) {
        console.error(error)
        setError('The approval queue could not be loaded.')
      } finally {
        setLoading(false)
      }
    }

    fetchQueue()
  }, [user, navigate])

  const handleAction = async () => {
    if (!selectedItem) return
    setSaving(true)
    setError('')
    try {
      await adminAPI.decideApproval(selectedItem, action, notes)
      setItems(items.map(item =>
        (item.id || item._id) === selectedItem
          ? { ...item, status: action === 'approve' ? 'approved' : 'rejected' }
          : item
      ))
      setSelectedItem(null)
      setNotes('')
    } catch (requestError: any) {
      console.error(requestError)
      setError(requestError.response?.data?.detail || 'The submission could not be processed.')
    } finally {
      setSaving(false)
    }
  }

  if (loading) return <div className="flex items-center justify-center h-screen">Loading...</div>

  const pendingItems = items.filter(item => item.status === 'pending')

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
            <h1 className="text-2xl font-bold text-slate-900">Data Approval Queue</h1>
            <p className="text-sm text-slate-500 mt-1">Review and approve college submissions</p>
          </div>
        </div>
      </header>

      {/* Content */}
      <main className="max-w-7xl mx-auto px-6 py-8">
        {error && <div role="alert" className="mb-5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">{error}</div>}
        {pendingItems.length === 0 ? (
          <div className="bg-white border border-slate-200 rounded-lg p-8 text-center">
            <p className="text-slate-600">No pending items in queue</p>
          </div>
        ) : (
          <div className="space-y-4">
            {pendingItems.map(item => (
                <div key={item.id || item._id} className="bg-white border border-slate-200 rounded-lg p-6">
                <div className="flex items-start justify-between mb-4">
                  <div className="flex items-start gap-4 flex-1">
                    <div className="mt-1">
                      {(item.data_type === 'document' || item.file_path) ? (
                        <FileText className="w-5 h-5 text-blue-600" />
                      ) : (
                        <Globe className="w-5 h-5 text-green-600" />
                      )}
                    </div>
                    <div>
                      <h3 className="font-semibold text-slate-900">{item.title}</h3>
                      <p className="text-sm text-slate-600 mt-1">{item.description}</p>
                      <div className="flex items-center gap-4 mt-2 text-xs text-slate-500">
                        <span className="capitalize">{item.data_type}</span>
                        <span>•</span>
                        <span>{item.college_name || item.college || 'N/A'}</span>
                        <span>•</span>
                        <span>{new Date(item.created_at).toLocaleDateString()}</span>
                      </div>
                      {item.url && <a href={item.url} target="_blank" rel="noopener noreferrer" className="mt-3 inline-block break-all text-sm font-medium text-primary-700 hover:underline">{item.url}</a>}
                      {item.original_filename && <p className="mt-3 text-sm text-slate-600">File: {item.original_filename}</p>}
                    </div>
                  </div>
                  <span className="inline-block px-3 py-1 bg-yellow-100 text-yellow-700 rounded-full text-xs font-semibold whitespace-nowrap ml-4">
                    {item.status}
                  </span>
                </div>
                <div className="flex gap-2">
                  <button
                    onClick={() => {
                      setSelectedItem(item.id || item._id)
                      setAction('approve')
                    }}
                    className="flex items-center gap-2 px-4 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700 transition-colors text-sm font-medium"
                  >
                    <Check className="w-4 h-4" />
                    Approve
                  </button>
                  <button
                    onClick={() => {
                      setSelectedItem(item.id || item._id)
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
        {selectedItem && (
          <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center p-4 z-50">
            <div className="bg-white rounded-lg p-6 max-w-md w-full">
              <h2 className="text-xl font-bold text-slate-900 mb-4">
                {action === 'approve' ? 'Approve Submission' : 'Reject Submission'}
              </h2>
              <div className="mb-4">
                <label className="block text-sm font-medium text-slate-700 mb-2">Notes (optional)</label>
                <textarea
                  value={notes}
                  onChange={e => setNotes(e.target.value)}
                  placeholder="Add notes about this submission..."
                  rows={4}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
                />
              </div>
              <div className="flex gap-3">
                <button
                  onClick={() => setSelectedItem(null)}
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
                  {saving ? 'Saving…' : action === 'approve' ? 'Approve & index' : 'Reject'}
                </button>
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  )
}
