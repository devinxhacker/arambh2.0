import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  ArrowUpRight, Building2, ClipboardCheck, FileCheck2, LogOut, RefreshCw, Users,
} from 'lucide-react'
import { useAuth } from '../hooks/useAuth'
import { adminAPI } from '../services/api'
import { StatsCard } from '../components/admin/StatsCard'

interface DashboardData {
  total_users: number
  total_colleges: number
  pending_approvals: {
    college_admin_requests: number
    data_submissions: number
  }
}

const sections = [
  {
    title: 'User management',
    description: 'Review accounts, roles, and access.',
    href: '/admin/users',
    icon: Users,
    tone: 'text-blue-700 bg-blue-50',
  },
  {
    title: 'Colleges',
    description: 'Maintain the institutions in Arambh.',
    href: '/admin/colleges',
    icon: Building2,
    tone: 'text-violet-700 bg-violet-50',
  },
  {
    title: 'College admin requests',
    description: 'Verify and assign college administrators.',
    href: '/admin/college-admin-requests',
    icon: ClipboardCheck,
    tone: 'text-amber-700 bg-amber-50',
  },
  {
    title: 'Data approvals',
    description: 'Review documents and web submissions.',
    href: '/admin/approval-queue',
    icon: FileCheck2,
    tone: 'text-emerald-700 bg-emerald-50',
  },
]

export default function AdminDashboardPage() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [dashboard, setDashboard] = useState<DashboardData | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const loadDashboard = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const { data } = await adminAPI.getDashboard()
      setDashboard(data)
    } catch (requestError) {
      console.error(requestError)
      setError('We could not load the dashboard right now. Check your connection and try again.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    if (user?.role !== 'admin' && user?.role !== 'superadmin') {
      navigate('/chat', { replace: true })
      return
    }
    void loadDashboard()
  }, [user?.role, navigate, loadDashboard])

  const handleLogout = async () => {
    await logout()
    navigate('/login')
  }

  const pendingRequests = dashboard?.pending_approvals?.college_admin_requests ?? 0
  const pendingSubmissions = dashboard?.pending_approvals?.data_submissions ?? 0

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200/80 bg-white">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-4 sm:px-6 lg:px-8">
          <div className="flex items-center gap-3">
            <div className="brand-mark">अ</div>
            <div>
              <p className="text-xs font-semibold uppercase tracking-[0.16em] text-primary-700">Arambh Console</p>
              <h1 className="font-display text-lg font-bold text-slate-950">Admin overview</h1>
            </div>
          </div>
          <div className="flex items-center gap-2 sm:gap-4">
            <span className="hidden text-sm text-slate-500 sm:block">{user?.email}</span>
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
        <section className="mb-8 flex flex-col justify-between gap-4 rounded-3xl bg-gradient-to-br from-slate-950 via-slate-900 to-primary-900 px-6 py-7 text-white shadow-soft sm:px-8 sm:py-9 md:flex-row md:items-end">
          <div>
            <p className="mb-2 text-sm font-medium text-blue-200">Operations at a glance</p>
            <h2 className="font-display text-2xl font-bold sm:text-3xl">
              Welcome back{user?.name ? `, ${user.name.split(' ')[0]}` : ''}
            </h2>
            <p className="mt-2 max-w-xl text-sm leading-6 text-slate-300">
              Manage college data, review submissions, and keep the admissions knowledge base up to date.
            </p>
          </div>
          <button type="button" onClick={() => navigate('/admin')} className="btn-light">
            Open crawler & documents
            <ArrowUpRight className="h-4 w-4" />
          </button>
        </section>

        {error && (
          <div role="alert" className="mb-6 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
            <span>{error}</span>
            <button type="button" onClick={loadDashboard} className="font-semibold underline underline-offset-2">Retry</button>
          </div>
        )}

        <section aria-label="Platform statistics" className="mb-9 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <StatsCard icon={Users} label="Total users" value={loading ? '—' : dashboard?.total_users ?? 0} color="text-blue-700" />
          <StatsCard icon={Building2} label="Colleges" value={loading ? '—' : dashboard?.total_colleges ?? 0} color="text-violet-700" />
          <StatsCard icon={ClipboardCheck} label="Admin requests" value={loading ? '—' : pendingRequests} color="text-amber-700" subtitle="Awaiting review" />
          <StatsCard icon={FileCheck2} label="Data submissions" value={loading ? '—' : pendingSubmissions} color="text-emerald-700" subtitle="Awaiting approval" />
        </section>

        <section>
          <div className="mb-4 flex items-end justify-between gap-4">
            <div>
              <p className="eyebrow">Workspace</p>
              <h2 className="mt-1 font-display text-xl font-bold text-slate-950">Management</h2>
            </div>
            <span className="hidden text-sm text-slate-500 sm:block">Choose an area to continue</span>
          </div>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {sections.map(({ title, description, href, icon: Icon, tone }) => (
              <button
                type="button"
                key={href}
                onClick={() => navigate(href)}
                className="group flex items-start gap-4 rounded-2xl border border-slate-200 bg-white p-5 text-left shadow-card transition hover:-translate-y-0.5 hover:border-primary-200 hover:shadow-soft sm:p-6"
              >
                <span className={`grid h-11 w-11 shrink-0 place-items-center rounded-xl ${tone}`}>
                  <Icon className="h-5 w-5" />
                </span>
                <span className="min-w-0 flex-1">
                  <span className="flex items-center justify-between gap-3 font-semibold text-slate-900">
                    {title}
                    <ArrowUpRight className="h-4 w-4 shrink-0 text-slate-400 transition group-hover:text-primary-700" />
                  </span>
                  <span className="mt-1 block text-sm leading-5 text-slate-500">{description}</span>
                </span>
              </button>
            ))}
          </div>
        </section>
      </main>
    </div>
  )
}
