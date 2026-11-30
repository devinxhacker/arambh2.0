import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  ArrowUpRight, Building2, CheckCircle2, Clock3, FileCheck2, FileUp, LogOut, RefreshCw,
} from 'lucide-react'
import { useAuth } from '../hooks/useAuth'
import { collegeAdminAPI } from '../services/api'
import { StatsCard } from '../components/admin/StatsCard'

interface Submission {
  id: string
  title: string
  description?: string
  status: string
  created_at?: string
}

interface DashboardData {
  college: { name: string; city?: string; state?: string }
  stats: {
    pending_approvals: number
    approved_submissions: number
    rejected_submissions: number
    total_submissions: number
  }
  recent_submissions: Submission[]
}

export default function CollegeAdminDashboardPage() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [dashboard, setDashboard] = useState<DashboardData | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const loadDashboard = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const { data } = await collegeAdminAPI.getDashboard()
      setDashboard(data)
    } catch (requestError) {
      console.error(requestError)
      setError('We could not load your college workspace. Please retry in a moment.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    if (user?.role !== 'college_admin') {
      navigate('/chat', { replace: true })
      return
    }
    void loadDashboard()
  }, [user?.role, navigate, loadDashboard])

  const handleLogout = async () => {
    await logout()
    navigate('/login')
  }

  const stats = dashboard?.stats

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200/80 bg-white">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-4 sm:px-6 lg:px-8">
          <div className="flex items-center gap-3">
            <div className="brand-mark">अ</div>
            <div>
              <p className="text-xs font-semibold uppercase tracking-[0.16em] text-primary-700">College workspace</p>
              <h1 className="font-display text-lg font-bold text-slate-950">Dashboard</h1>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button type="button" onClick={loadDashboard} className="icon-button" aria-label="Refresh dashboard">
              <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            </button>
            <button type="button" onClick={handleLogout} className="btn-secondary !px-3 !py-2">
              <LogOut className="h-4 w-4" />
              <span className="hidden sm:inline">Sign out</span>
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        <section className="mb-8 flex flex-col justify-between gap-5 rounded-3xl bg-gradient-to-br from-primary-950 via-primary-900 to-indigo-800 px-6 py-7 text-white shadow-soft sm:px-8 sm:py-9 md:flex-row md:items-end">
          <div>
            <p className="mb-2 flex items-center gap-2 text-sm font-medium text-blue-200">
              <Building2 className="h-4 w-4" />
              {dashboard?.college?.city
                ? `${dashboard.college.city}${dashboard.college.state ? `, ${dashboard.college.state}` : ''}`
                : 'Your institution'}
            </p>
            <h2 className="font-display text-2xl font-bold sm:text-3xl">
              {dashboard?.college?.name || 'Welcome to your workspace'}
            </h2>
            <p className="mt-2 max-w-xl text-sm leading-6 text-slate-300">
              Share verified college information and track each submission through review.
            </p>
          </div>
          <button type="button" onClick={() => navigate('/college-admin/upload')} className="btn-light">
            Submit college data
            <ArrowUpRight className="h-4 w-4" />
          </button>
        </section>

        {error && (
          <div role="alert" className="mb-6 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
            <span>{error}</span>
            <button type="button" onClick={loadDashboard} className="font-semibold underline underline-offset-2">Retry</button>
          </div>
        )}

        <section aria-label="Submission statistics" className="mb-9 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <StatsCard icon={FileCheck2} label="Total submissions" value={loading ? '—' : stats?.total_submissions ?? 0} color="text-primary-700" />
          <StatsCard icon={Clock3} label="Awaiting review" value={loading ? '—' : stats?.pending_approvals ?? 0} color="text-amber-700" />
          <StatsCard icon={CheckCircle2} label="Approved" value={loading ? '—' : stats?.approved_submissions ?? 0} color="text-emerald-700" />
          <StatsCard icon={FileUp} label="Needs attention" value={loading ? '—' : stats?.rejected_submissions ?? 0} color="text-rose-700" subtitle="Rejected submissions" />
        </section>

        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-card sm:p-6">
          <div className="mb-5 flex items-center justify-between gap-3">
            <div>
              <p className="eyebrow">Activity</p>
              <h2 className="mt-1 font-display text-lg font-bold text-slate-950">Recent submissions</h2>
            </div>
            <button type="button" onClick={() => navigate('/college-admin/submissions')} className="btn-secondary">
              View all
              <ArrowUpRight className="h-4 w-4" />
            </button>
          </div>
          {loading ? (
            <p className="py-8 text-center text-sm text-slate-500">Loading your submissions…</p>
          ) : dashboard?.recent_submissions?.length ? (
            <div className="divide-y divide-slate-100">
              {dashboard.recent_submissions.map((submission) => (
                <div key={submission.id} className="flex flex-col gap-2 py-4 first:pt-0 last:pb-0 sm:flex-row sm:items-center sm:justify-between">
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-slate-900">{submission.title}</p>
                    <p className="mt-1 line-clamp-1 text-xs text-slate-500">{submission.description || 'No description provided'}</p>
                  </div>
                  <span className={`status-pill status-${submission.status}`}>{submission.status}</span>
                </div>
              ))}
            </div>
          ) : (
            <div className="rounded-xl bg-slate-50 px-4 py-8 text-center">
              <p className="text-sm font-medium text-slate-700">No submissions yet</p>
              <p className="mt-1 text-sm text-slate-500">Upload a document or official webpage to get started.</p>
            </div>
          )}
        </section>
      </main>
    </div>
  )
}
