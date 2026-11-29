import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { FileUp, Eye, LogOut } from 'lucide-react'
import { useAuth } from '../hooks/useAuth'
import { StatsCard } from '../components/admin/StatsCard'

export default function CollegeAdminDashboardPage() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [dashboardData, setDashboardData] = useState<any>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (user?.role !== 'college_admin') {
      navigate('/chat')
      return
    }

    const fetchDashboard = async () => {
      try {
        const response = await fetch('/api/college-admin/dashboard', {
          headers: { Authorization: `Bearer ${localStorage.getItem('token')}` },
        })
        if (!response.ok) throw new Error('Failed to fetch dashboard')
        const data = await response.json()
        setDashboardData(data)
      } catch (error) {
        console.error(error)
      } finally {
        setLoading(false)
      }
    }

    fetchDashboard()
  }, [user, navigate])

  const handleLogout = async () => {
    await logout()
    navigate('/login')
  }

  if (loading) return <div className="flex items-center justify-center h-screen">Loading...</div>

  return (
    <div className="min-h-screen bg-slate-50">
      {/* Header */}
      <header className="bg-white border-b border-slate-200 px-6 py-4">
        <div className="max-w-7xl mx-auto flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">College Admin Portal</h1>
            <p className="text-sm text-slate-500 mt-1">{dashboardData?.college?.name}</p>
          </div>
          <button
            onClick={handleLogout}
            className="flex items-center gap-2 px-4 py-2 text-slate-600 hover:text-slate-900 hover:bg-slate-100 rounded-lg transition-colors"
          >
            <LogOut className="w-4 h-4" />
            Logout
          </button>
        </div>
      </header>

      {/* Content */}
      <main className="max-w-7xl mx-auto px-6 py-8">
        {/* Stats */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-8">
          <StatsCard
            icon={FileUp}
            label="Pending Approvals"
            value={dashboardData?.stats?.pending_approvals || 0}
            color="yellow"
          />
          <StatsCard
            icon={Eye}
            label="Approved"
            value={dashboardData?.stats?.approved_submissions || 0}
            color="green"
          />
          <StatsCard
            icon={Eye}
            label="Rejected"
            value={dashboardData?.stats?.rejected_submissions || 0}
            color="red"
          />
        </div>

        {/* Navigation */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-8">
          <button
            onClick={() => navigate('/college-admin/upload')}
            className="p-6 bg-white border border-slate-200 rounded-lg hover:border-primary-300 hover:shadow-md transition-all text-left"
          >
            <FileUp className="w-8 h-8 text-primary-600 mb-2" />
            <h3 className="font-semibold text-slate-900">Upload Data</h3>
            <p className="text-sm text-slate-500 mt-1">Submit documents or web pages for approval</p>
          </button>

          <button
            onClick={() => navigate('/college-admin/submissions')}
            className="p-6 bg-white border border-slate-200 rounded-lg hover:border-primary-300 hover:shadow-md transition-all text-left"
          >
            <Eye className="w-8 h-8 text-primary-600 mb-2" />
            <h3 className="font-semibold text-slate-900">View Submissions</h3>
            <p className="text-sm text-slate-500 mt-1">Track your submissions and approvals</p>
          </button>
        </div>

        {/* Recent Activity */}
        <div className="bg-white border border-slate-200 rounded-lg p-6">
          <h2 className="text-lg font-semibold text-slate-900 mb-4">Recent Submissions</h2>
          {dashboardData?.recent_submissions && dashboardData.recent_submissions.length > 0 ? (
            <div className="space-y-3">
              {dashboardData.recent_submissions.map((item: any) => (
                <div key={item.id} className="flex items-center justify-between p-3 bg-slate-50 rounded-lg">
                  <div>
                    <p className="font-medium text-slate-900">{item.title}</p>
                    <p className="text-xs text-slate-500 mt-1">{item.description?.substring(0, 100)}</p>
                  </div>
                  <span className={`inline-block px-3 py-1 rounded-full text-xs font-semibold ${
                    item.status === 'pending' ? 'bg-yellow-100 text-yellow-700' :
                    item.status === 'approved' ? 'bg-green-100 text-green-700' :
                    'bg-red-100 text-red-700'
                  }`}>
                    {item.status}
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-slate-500 text-sm">No recent submissions</p>
          )}
        </div>
      </main>
    </div>
  )
}
