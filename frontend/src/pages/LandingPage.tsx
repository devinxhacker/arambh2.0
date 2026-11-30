import { useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowRight, BadgeCheck, BookOpenCheck, Building2, FileSearch2, GraduationCap,
  MessageSquareText, SearchCheck, ShieldCheck, Sparkles,
} from 'lucide-react'
import { RequestCollegeAdminModal } from '../components/RequestCollegeAdminModal'
import { useAuth } from '../hooks/useAuth'
import { userAPI } from '../services/api'

const features = [
  {
    icon: MessageSquareText,
    title: 'Ask in plain language',
    description: 'Get clear answers about fees, cutoffs, branches, placements, and admissions.',
  },
  {
    icon: SearchCheck,
    title: 'Find the right details',
    description: 'Search college information with context instead of digging through pages.',
  },
  {
    icon: BookOpenCheck,
    title: 'Grounded in sources',
    description: 'Answers use available college documents and show where key details came from.',
  },
  {
    icon: Building2,
    title: 'Compare colleges',
    description: 'Review important factors side by side to make your shortlist easier.',
  },
  {
    icon: Sparkles,
    title: 'Made for Maharashtra',
    description: 'Explore engineering and polytechnic admissions in English, Hindi, or Marathi.',
  },
  {
    icon: ShieldCheck,
    title: 'Honest about uncertainty',
    description: 'When reliable details are missing, Arambh says so rather than guessing.',
  },
]

export default function LandingPage() {
  const { user } = useAuth()
  const [showCollegeAdminModal, setShowCollegeAdminModal] = useState(false)
  const [requestError, setRequestError] = useState('')

  const handleRequestCollegeAdmin = async (data: { college_name: string; college_details: string }) => {
    setRequestError('')
    try {
      await userAPI.requestCollegeAdmin(data)
      setShowCollegeAdminModal(false)
    } catch (error) {
      console.error(error)
      setRequestError('Your request could not be submitted. Please try again.')
      throw error
    }
  }

  const destination = user?.role === 'admin' || user?.role === 'superadmin'
    ? '/admin/dashboard'
    : user?.role === 'college_admin'
      ? '/college-admin/dashboard'
      : '/chat'

  return (
    <div className="min-h-screen overflow-hidden bg-[#f7f8fc] text-slate-950">
      <header className="relative z-10 border-b border-slate-200/70 bg-white/80 backdrop-blur-xl">
        <nav className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-4 sm:px-6 lg:px-8" aria-label="Main navigation">
          <Link to="/" className="flex items-center gap-3">
            <span className="brand-mark">अ</span>
            <span>
              <span className="block font-display text-lg font-bold leading-tight tracking-tight">Arambh</span>
              <span className="block text-[11px] font-medium text-slate-500">College admissions, clearer</span>
            </span>
          </Link>
          <div className="flex items-center gap-2 sm:gap-3">
            <Link to="/colleges" className="hidden rounded-xl px-3 py-2 text-sm font-medium text-slate-600 transition hover:bg-slate-100 hover:text-slate-950 sm:inline-flex">
              Explore colleges
            </Link>
            {user ? (
              <>
                <Link to={destination} className="btn-secondary !px-3 !py-2 sm:!px-4 sm:!py-2.5">
                  Dashboard
                </Link>
                {user.role === 'user' && (
                  <button type="button" onClick={() => setShowCollegeAdminModal(true)} className="btn-primary !px-3 !py-2 sm:!px-4 sm:!py-2.5">
                    Request access
                  </button>
                )}
              </>
            ) : (
              <>
                <Link to="/login" className="rounded-xl px-3 py-2 text-sm font-semibold text-slate-600 transition hover:bg-slate-100 hover:text-slate-950">
                  Sign in
                </Link>
                <Link to="/register" className="btn-primary !px-3 !py-2 sm:!px-4 sm:!py-2.5">
                  Get started
                  <ArrowRight className="h-4 w-4" />
                </Link>
              </>
            )}
          </div>
        </nav>
      </header>

      <main>
        <section className="relative isolate">
          <div className="pointer-events-none absolute -right-36 -top-40 -z-10 h-[34rem] w-[34rem] rounded-full bg-blue-200/35 blur-3xl" />
          <div className="pointer-events-none absolute -left-40 top-40 -z-10 h-[30rem] w-[30rem] rounded-full bg-orange-100/70 blur-3xl" />
          <div className="mx-auto grid max-w-7xl items-center gap-12 px-4 pb-20 pt-16 sm:px-6 sm:pt-24 lg:grid-cols-[1.05fr_0.95fr] lg:px-8 lg:pb-28 lg:pt-28">
            <div className="animate-fade-in">
              <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-primary-100 bg-white/80 px-3.5 py-2 text-xs font-semibold text-primary-800 shadow-sm">
                <span className="grid h-5 w-5 place-items-center rounded-full bg-primary-100">
                  <GraduationCap className="h-3.5 w-3.5" />
                </span>
                A calmer way to navigate college admissions
              </div>
              <h1 className="max-w-3xl font-display text-4xl font-bold leading-[1.08] tracking-tight text-slate-950 sm:text-5xl lg:text-6xl">
                Make your next
                <span className="mt-1 block bg-gradient-to-r from-primary-700 via-blue-700 to-indigo-700 bg-clip-text text-transparent">
                  college decision
                </span>
                with confidence.
              </h1>
              <p className="mt-6 max-w-xl text-base leading-7 text-slate-600 sm:text-lg sm:leading-8">
                Research engineering and polytechnic colleges with an assistant that helps you find the details, understand the trade-offs, and follow the sources.
              </p>
              <div className="mt-8 flex flex-col gap-3 sm:flex-row">
                <Link to={user ? destination : '/register'} className="btn-primary min-h-12 !rounded-2xl !px-6">
                  Start exploring
                  <ArrowRight className="h-4 w-4" />
                </Link>
                <Link to="/colleges" className="btn-secondary min-h-12 !rounded-2xl !px-6">
                  Browse colleges
                  <Building2 className="h-4 w-4" />
                </Link>
              </div>
              <div className="mt-7 flex flex-wrap items-center gap-x-6 gap-y-3 text-xs font-medium text-slate-500">
                <span className="inline-flex items-center gap-2"><BadgeCheck className="h-4 w-4 text-emerald-600" /> Sources shown with answers</span>
                <span className="inline-flex items-center gap-2"><ShieldCheck className="h-4 w-4 text-primary-700" /> Clear about what it can verify</span>
              </div>
            </div>

            <div className="relative mx-auto w-full max-w-xl animate-slide-up">
              <div className="absolute -inset-4 rounded-[2rem] bg-gradient-to-br from-primary-100 via-white to-orange-100 blur-xl" />
              <div className="relative overflow-hidden rounded-[1.75rem] border border-white bg-white p-5 shadow-[0_32px_80px_-40px_rgba(15,23,42,0.42)] sm:p-7">
                <div className="flex items-center justify-between border-b border-slate-100 pb-5">
                  <div className="flex items-center gap-3">
                    <div className="grid h-10 w-10 place-items-center rounded-2xl bg-primary-700 text-white shadow-sm">
                      <GraduationCap className="h-5 w-5" />
                    </div>
                    <div>
                      <p className="text-sm font-bold text-slate-900">Your admissions research</p>
                      <p className="mt-0.5 text-xs text-slate-500">One place to compare what matters</p>
                    </div>
                  </div>
                  <span className="rounded-full bg-emerald-50 px-2.5 py-1 text-[11px] font-semibold text-emerald-700">Ready to explore</span>
                </div>

                <div className="py-6">
                  <p className="text-xs font-semibold uppercase tracking-[0.14em] text-slate-400">Start with a question</p>
                  <div className="mt-3 rounded-2xl border border-slate-200 bg-slate-50 p-4">
                    <p className="text-sm leading-6 text-slate-700">“Help me compare engineering colleges by fees, placements, and CSE cutoffs.”</p>
                    <div className="mt-4 flex items-center justify-between border-t border-slate-200 pt-3">
                      <span className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500">
                        <MessageSquareText className="h-3.5 w-3.5" /> Ask Arambh
                      </span>
                      <span className="grid h-8 w-8 place-items-center rounded-xl bg-primary-700 text-white"><ArrowRight className="h-4 w-4" /></span>
                    </div>
                  </div>
                </div>

                <div className="grid grid-cols-3 gap-2">
                  {[
                    { label: 'Fees', value: 'Plan costs' },
                    { label: 'Cutoffs', value: 'Check fit' },
                    { label: 'Placements', value: 'Compare outcomes' },
                  ].map((item) => (
                    <div key={item.label} className="rounded-xl border border-slate-100 bg-white p-3">
                      <p className="text-xs font-semibold text-slate-800">{item.label}</p>
                      <p className="mt-1 text-[10px] leading-4 text-slate-500">{item.value}</p>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </section>

        <section className="border-y border-slate-200/70 bg-white py-7">
          <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-4 px-4 text-center sm:px-6 md:flex-row md:text-left lg:px-8">
            <p className="text-sm font-semibold text-slate-700">Built around the questions students actually ask</p>
            <div className="flex flex-wrap justify-center gap-2">
              {['Fees & scholarships', 'Branches & seats', 'Cutoffs', 'Placements', 'College comparisons'].map((topic) => (
                <span key={topic} className="rounded-full bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-600 ring-1 ring-inset ring-slate-200">
                  {topic}
                </span>
              ))}
            </div>
          </div>
        </section>

        <section className="mx-auto max-w-7xl px-4 py-20 sm:px-6 lg:px-8 lg:py-24">
          <div className="mx-auto mb-11 max-w-2xl text-center">
            <p className="eyebrow">A better research experience</p>
            <h2 className="mt-3 font-display text-3xl font-bold tracking-tight text-slate-950 sm:text-4xl">
              Less searching. More clarity.
            </h2>
            <p className="mt-4 text-base leading-7 text-slate-600">
              Bring college information together, ask follow-up questions, and keep the important details easy to understand.
            </p>
          </div>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {features.map(({ icon: Icon, title, description }, index) => (
              <article key={title} className="group rounded-2xl border border-slate-200/80 bg-white p-6 shadow-card transition duration-200 hover:-translate-y-1 hover:border-primary-200 hover:shadow-soft">
                <span className={`grid h-11 w-11 place-items-center rounded-2xl ${index % 2 === 0 ? 'bg-primary-50 text-primary-700' : 'bg-orange-50 text-orange-700'}`}>
                  <Icon className="h-5 w-5" />
                </span>
                <h3 className="mt-5 font-display text-base font-bold text-slate-900">{title}</h3>
                <p className="mt-2 text-sm leading-6 text-slate-600">{description}</p>
              </article>
            ))}
          </div>
        </section>

        <section className="px-4 pb-20 sm:px-6 lg:px-8">
          <div className="mx-auto flex max-w-7xl flex-col items-start justify-between gap-6 rounded-[2rem] bg-slate-950 px-6 py-9 text-white sm:px-10 sm:py-11 md:flex-row md:items-center">
            <div>
              <p className="text-sm font-semibold text-blue-200">Your shortlist starts here</p>
              <h2 className="mt-2 font-display text-2xl font-bold sm:text-3xl">Find the answers that move you forward.</h2>
              <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-300">Explore colleges or ask a question in the language you’re comfortable with.</p>
            </div>
            <Link to={user ? destination : '/register'} className="btn-light shrink-0">
              Get started
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </section>
      </main>

      <footer className="border-t border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-3 px-4 py-6 text-center sm:px-6 md:flex-row md:text-left lg:px-8">
          <Link to="/" className="flex items-center gap-2">
            <span className="grid h-7 w-7 place-items-center rounded-lg bg-saffron-500 text-xs font-bold text-white">अ</span>
            <span className="font-display text-sm font-bold">Arambh</span>
          </Link>
          <p className="text-xs text-slate-500">College admissions research, made more understandable.</p>
          <Link to="/colleges" className="text-xs font-semibold text-primary-700 hover:text-primary-900">Explore colleges</Link>
        </div>
      </footer>

      {requestError && <p role="alert" className="fixed bottom-4 right-4 z-40 rounded-xl bg-red-50 px-4 py-3 text-sm text-red-800 shadow-soft">{requestError}</p>}
      <RequestCollegeAdminModal
        isOpen={showCollegeAdminModal}
        onClose={() => setShowCollegeAdminModal(false)}
        onSubmit={handleRequestCollegeAdmin}
      />
    </div>
  )
}
