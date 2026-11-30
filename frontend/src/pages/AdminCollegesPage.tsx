import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowLeft, Plus, Trash2 } from 'lucide-react'
import { useAuth } from '../hooks/useAuth'
import { adminAPI } from '../services/api'

export default function AdminCollegesPage() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const [colleges, setColleges] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [showForm, setShowForm] = useState(false)
  const [formData, setFormData] = useState({ name: '', city: '', state: '', website: '', type: 'engineering' })

  useEffect(() => {
    if (user?.role !== 'admin') {
      navigate('/chat')
      return
    }

    const fetchColleges = async () => {
      try {
        const { data } = await adminAPI.getColleges()
        setColleges(data.colleges || [])
      } catch (error) {
        console.error(error)
      } finally {
        setLoading(false)
      }
    }

    fetchColleges()
  }, [user, navigate])

  const handleAddCollege = async () => {
    try {
      await adminAPI.createCollege(formData)
      const { data } = await adminAPI.getColleges()
      setColleges(data.colleges || [])
      setFormData({ name: '', city: '', state: '', website: '', type: 'engineering' })
      setShowForm(false)
    } catch (error) {
      console.error(error)
    }
  }

  const handleDeleteCollege = async (collegeId: string) => {
    try {
      await adminAPI.deleteCollege(collegeId)
      setColleges(colleges.filter(c => (c.id || c._id) !== collegeId))
    } catch (error) {
      console.error(error)
    }
  }

  if (loading) return <div className="flex items-center justify-center h-screen">Loading...</div>

  return (
    <div className="min-h-screen bg-slate-50">
      {/* Header */}
      <header className="bg-white border-b border-slate-200 px-6 py-4">
        <div className="max-w-7xl mx-auto flex items-center justify-between">
          <div className="flex items-center gap-4">
            <button
              onClick={() => navigate('/admin/dashboard')}
              className="p-2 hover:bg-slate-100 rounded-lg transition-colors"
            >
              <ArrowLeft className="w-5 h-5 text-slate-600" />
            </button>
            <div>
              <h1 className="text-2xl font-bold text-slate-900">College Management</h1>
              <p className="text-sm text-slate-500 mt-1">Add, edit, or manage colleges</p>
            </div>
          </div>
          <button
            onClick={() => setShowForm(true)}
            className="flex items-center gap-2 px-4 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 transition-colors"
          >
            <Plus className="w-4 h-4" />
            Add College
          </button>
        </div>
      </header>

      {/* Content */}
      <main className="max-w-7xl mx-auto px-6 py-8">
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {colleges.map(college => (
            <div key={college.id || college._id} className="bg-white border border-slate-200 rounded-lg p-6 hover:shadow-md transition-shadow">
              <h3 className="font-semibold text-slate-900 mb-2">{college.name}</h3>
              <div className="space-y-1 text-sm text-slate-600 mb-4">
                <p>{college.location?.city || college.city}, {college.location?.state || college.state}</p>
                {college.website && <a href={college.website} target="_blank" rel="noreferrer" className="block text-primary-600 truncate">{college.website}</a>}
                <p className="text-xs text-slate-500">{college.college_type || college.type || 'N/A'}</p>
              </div>
              <button
                onClick={() => handleDeleteCollege(college.id || college._id)}
                className="w-full flex items-center justify-center gap-2 px-3 py-2 text-red-600 hover:bg-red-50 rounded-lg transition-colors"
              >
                <Trash2 className="w-4 h-4" />
                Delete
              </button>
            </div>
          ))}
        </div>

        {/* Add College Form Modal */}
        {showForm && (
          <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center p-4 z-50">
            <div className="bg-white rounded-lg p-6 max-w-md w-full">
              <h2 className="text-xl font-bold text-slate-900 mb-4">Add New College</h2>
              <div className="space-y-3">
                <input
                  type="text"
                  placeholder="College Name"
                  value={formData.name}
                  onChange={e => setFormData({ ...formData, name: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
                />
                <input
                  type="text"
                  placeholder="City"
                  value={formData.city}
                  onChange={e => setFormData({ ...formData, city: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
                />
                <input
                  type="text"
                  placeholder="State"
                  value={formData.state}
                  onChange={e => setFormData({ ...formData, state: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
                />
                <input
                  type="url"
                  placeholder="Website"
                  value={formData.website}
                  onChange={e => setFormData({ ...formData, website: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
                />
                <select
                  value={formData.type}
                  onChange={e => setFormData({ ...formData, type: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
                >
                  <option value="">Select Type</option>
                  <option value="engineering">Engineering</option>
                  <option value="polytechnic">Polytechnic</option>
                  <option value="management">Management</option>
                </select>
              </div>
              <div className="flex gap-3 mt-6">
                <button
                  onClick={() => setShowForm(false)}
                  className="flex-1 px-4 py-2 border border-slate-300 text-slate-700 rounded-lg hover:bg-slate-50 transition-colors"
                >
                  Cancel
                </button>
                <button
                  onClick={handleAddCollege}
                  className="flex-1 px-4 py-2 bg-primary-600 text-white rounded-lg hover:bg-primary-700 transition-colors"
                >
                  Add
                </button>
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  )
}
