import { useState } from 'react'
import { X } from 'lucide-react'

interface RequestCollegeAdminModalProps {
  isOpen: boolean
  onClose: () => void
  onSubmit: (data: { college_name: string; college_details: string }) => void
}

export function RequestCollegeAdminModal({ isOpen, onClose, onSubmit }: RequestCollegeAdminModalProps) {
  const [formData, setFormData] = useState({ college_name: '', college_details: '' })
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const handleSubmit = async () => {
    if (!formData.college_name || !formData.college_details) return

    setLoading(true)
    setError('')
    try {
      await onSubmit(formData)
      setFormData({ college_name: '', college_details: '' })
      onClose()
    } catch {
      setError('We could not submit your request. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  if (!isOpen) return null

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center p-4 z-50">
      <div className="bg-white rounded-lg max-w-md w-full">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-200">
          <h2 className="text-xl font-bold text-slate-900">Request College Admin Role</h2>
          <button
            onClick={onClose}
            className="p-1 hover:bg-slate-100 rounded-lg transition-colors"
          >
            <X className="w-5 h-5 text-slate-600" />
          </button>
        </div>

        {/* Body */}
        <div className="px-6 py-4 space-y-4">
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">College Name</label>
            <input
              type="text"
              value={formData.college_name}
              onChange={e => setFormData({ ...formData, college_name: e.target.value })}
              placeholder="e.g., COEP Pune"
              className="w-full px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">Why do you want to be a college admin?</label>
            <textarea
              value={formData.college_details}
              onChange={e => setFormData({ ...formData, college_details: e.target.value })}
              placeholder="Tell us about your role and how you'll help manage college data..."
              rows={4}
              className="w-full px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
            />
          </div>

          <p className="text-xs text-slate-500">
            Your request will be reviewed by the admin team. You'll be notified once it's been processed.
          </p>
          {error && <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
        </div>

        {/* Footer */}
        <div className="flex gap-3 px-6 py-4 border-t border-slate-200">
          <button
            onClick={onClose}
            className="flex-1 px-4 py-2 border border-slate-300 text-slate-700 rounded-lg hover:bg-slate-50 transition-colors font-medium"
          >
            Cancel
          </button>
          <button
            onClick={handleSubmit}
            disabled={!formData.college_name || !formData.college_details || loading}
            className="flex-1 px-4 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 disabled:bg-slate-300 transition-colors font-medium"
          >
            {loading ? 'Submitting...' : 'Submit Request'}
          </button>
        </div>
      </div>
    </div>
  )
}
