import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowLeft, ArrowRight, Eye, EyeOff, GraduationCap, ShieldCheck } from 'lucide-react'
import { authAPI } from '../services/api'
import { useAuthStore } from '../store/authStore'

export default function RegisterPage() {
  const [form, setForm] = useState({ name: '', email: '', password: '' })
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const { setAuth } = useAuthStore()
  const navigate = useNavigate()

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      const res = await authAPI.register(form)
      const { user, access_token, refresh_token } = res.data
      setAuth(user, access_token, refresh_token)
      navigate('/chat')
    } catch (err: any) {
      setError(err.response?.data?.detail || 'We could not create your account. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="min-h-screen bg-white lg:grid lg:grid-cols-[1.05fr_0.95fr]">
      <section className="relative hidden overflow-hidden bg-slate-950 px-10 py-10 text-white lg:flex lg:flex-col lg:justify-between xl:px-16">
        <div className="absolute -right-36 -top-20 h-[30rem] w-[30rem] rounded-full bg-primary-700/40 blur-3xl" />
        <div className="absolute -bottom-40 -left-32 h-[28rem] w-[28rem] rounded-full bg-orange-500/15 blur-3xl" />
        <Link to="/" className="relative inline-flex items-center gap-3 self-start">
          <span className="brand-mark">अ</span>
          <span className="font-display text-xl font-bold">Arambh</span>
        </Link>
        <div className="relative max-w-xl py-16">
          <div className="mb-5 inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/5 px-3 py-1.5 text-xs font-medium text-blue-100">
            <GraduationCap className="h-4 w-4" />
            Start with the information that matters
          </div>
          <h1 className="font-display text-4xl font-bold leading-tight xl:text-5xl">
            A more confident college search starts here.
          </h1>
          <p className="mt-5 max-w-lg text-base leading-7 text-slate-300">
            Create an account to ask questions, save conversations, and compare college details at your own pace.
          </p>
          <div className="mt-9 flex items-center gap-3 rounded-2xl border border-white/10 bg-white/5 p-4">
            <span className="grid h-10 w-10 place-items-center rounded-xl bg-emerald-400/10 text-emerald-300">
              <ShieldCheck className="h-5 w-5" />
            </span>
            <div>
              <p className="text-sm font-semibold">Your research, in one place</p>
              <p className="mt-1 text-xs text-slate-400">Ask follow-up questions and revisit your sessions.</p>
            </div>
          </div>
        </div>
        <p className="relative text-xs text-slate-500">A student-first admissions research assistant.</p>
      </section>

      <section className="flex min-h-screen items-center justify-center px-4 py-10 sm:px-8">
        <div className="w-full max-w-md">
          <div className="mb-10 flex items-center justify-between">
            <Link to="/" className="inline-flex items-center gap-2 text-sm font-medium text-slate-500 transition hover:text-slate-900">
              <ArrowLeft className="h-4 w-4" />
              Back to home
            </Link>
            <Link to="/" className="flex items-center gap-2 lg:hidden">
              <span className="brand-mark !h-8 !w-8 !rounded-lg !text-sm">अ</span>
              <span className="font-display font-bold">Arambh</span>
            </Link>
          </div>

          <div className="mb-8">
            <p className="eyebrow">Get started</p>
            <h2 className="mt-2 font-display text-3xl font-bold tracking-tight text-slate-950">Create your account</h2>
            <p className="mt-2 text-sm leading-6 text-slate-500">Join Arambh to organize your college research.</p>
          </div>

          {error && (
            <div role="alert" className="mb-5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-5">
            <div>
              <label htmlFor="name" className="mb-2 block text-sm font-semibold text-slate-700">Full name</label>
              <input
                id="name"
                type="text"
                autoComplete="name"
                value={form.name}
                onChange={e => setForm(value => ({ ...value, name: e.target.value }))}
                className="input-field"
                placeholder="Your name"
                minLength={2}
                required
              />
            </div>
            <div>
              <label htmlFor="email" className="mb-2 block text-sm font-semibold text-slate-700">Email address</label>
              <input
                id="email"
                type="email"
                autoComplete="email"
                value={form.email}
                onChange={e => setForm(value => ({ ...value, email: e.target.value }))}
                className="input-field"
                placeholder="you@example.com"
                required
              />
            </div>
            <div>
              <label htmlFor="password" className="mb-2 block text-sm font-semibold text-slate-700">Password</label>
              <div className="relative">
                <input
                  id="password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="new-password"
                  value={form.password}
                  onChange={e => setForm(value => ({ ...value, password: e.target.value }))}
                  className="input-field pr-12"
                  placeholder="At least 8 characters"
                  minLength={8}
                  required
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(value => !value)}
                  className="absolute inset-y-0 right-2 grid w-9 place-items-center rounded-lg text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                >
                  {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>
            <button type="submit" disabled={loading} className="btn-primary min-h-12 w-full !rounded-xl">
              {loading ? 'Creating account…' : 'Create account'}
              {!loading && <ArrowRight className="h-4 w-4" />}
            </button>
          </form>

          <p className="mt-7 text-center text-sm text-slate-500">
            Already have an account? <Link to="/login" className="font-semibold text-primary-700 hover:text-primary-900">Sign in</Link>
          </p>
          <p className="mt-10 text-center text-xs leading-5 text-slate-400">
            Arambh is an information aid. Verify important admissions details with official college sources.
          </p>
        </div>
      </section>
    </main>
  )
}
