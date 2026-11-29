import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { Users, Building2, FileCheck, LogOut } from 'lucide-react'
import { useAuth } from '../hooks/useAuth'
import { StatsCard } from '../components/admin/StatsCard'
import { DataTable } from '../components/admin/DataTable'

export default function AdminDashboardPage() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [dashboardData, setDashboardData] = useState<any>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (user?.role !== 'admin') {
      navigate('/chat')
      return
    }
    
    const fetchDashboard = async () => {
      try {
        const response = await fetch('/api/admin/dashboard', {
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
            <h1 className="text-2xl font-bold text-slate-900">Admin Dashboard</h1>
            <p className="text-sm text-slate-500 mt-1">System analytics and management</p>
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
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
          <StatsCard
            icon={Users}
            label="Total Users"
            value={dashboardData?.stats?.total_users || 0}
            color="blue"
          />
          <StatsCard
            icon={Building2}
            label="Colleges"
            value={dashboardData?.stats?.total_colleges || 0}
            color="green"
          />
          <StatsCard
            icon={FileCheck}
            label="Pending Approvals"
            value={dashboardData?.stats?.pending_approvals || 0}
            color="yellow"
          />
          <StatsCard
            icon={Users}
            label="College Admin Requests"
            value={dashboardData?.stats?.pending_requests || 0}
            color="purple"
          />
        </div>

        {/* Navigation */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-8">
          <button
            onClick={() => navigate('/admin/users')}
            className="p-6 bg-white border border-slate-200 rounded-lg hover:border-primary-300 hover:shadow-md transition-all text-left"
          >
            <Users className="w-8 h-8 text-primary-600 mb-2" />
            <h3 className="font-semibold text-slate-900">User Management</h3>
            <p className="text-sm text-slate-500 mt-1">Manage users and assign roles</p>
          </button>

          <button
            onClick={() => navigate('/admin/colleges')}
            className="p-6 bg-white border border-slate-200 rounded-lg hover:border-primary-300 hover:shadow-md transition-all text-left"
          >
            <Building2 className="w-8 h-8 text-primary-600 mb-2" />
            <h3 className="font-semibold text-slate-900">College Management</h3>
            <p className="text-sm text-slate-500 mt-1">Add, edit, or delete colleges</p>
          </button>

          <button
            onClick={() => navigate('/admin/college-admin-requests')}
            className="p-6 bg-white border border-slate-200 rounded-lg hover:border-primary-300 hover:shadow-md transition-all text-left"
          >
            <FileCheck className="w-8 h-8 text-primary-600 mb-2" />
            <h3 className="font-semibold text-slate-900">College Admin Requests</h3>
            <p className="text-sm text-slate-500 mt-1">Review and approve requests</p>
          </button>

          <button
            onClick={() => navigate('/admin/approval-queue')}
            className="p-6 bg-white border border-slate-200 rounded-lg hover:border-primary-300 hover:shadow-md transition-all text-left"
          >
            <FileCheck className="w-8 h-8 text-primary-600 mb-2" />
            <h3 className="font-semibold text-slate-900">Data Approval Queue</h3>
            <p className="text-sm text-slate-500 mt-1">Review submitted data</p>
          </button>
        </div>

        {/* Recent Activity */}
        {dashboardData?.recent_approvals && (
          <div className="bg-white border border-slate-200 rounded-lg p-6">
            <h2 className="text-lg font-semibold text-slate-900 mb-4">Recent Approvals Needed</h2>
            <DataTable
              columns={['College', 'Type', 'Status', 'Created']}
              data={dashboardData.recent_approvals.map((item: any) => [
                item.college || 'N/A',
                item.type || 'N/A',
                item.status || 'N/A',
                new Date(item.created_at).toLocaleDateString(),
              ])}
            />
          </div>
        )}
      </main>
    </div>
  )
}
