import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowLeft, CheckCircle, Clock, Database, FileText, Globe, Pencil, Trash2, XCircle } from 'lucide-react'
import { useAuth } from '../hooks/useAuth'
import { collegeAdminAPI } from '../services/api'

interface Submission {
  id: string
  title: string
  description: string
  data_type: 'document' | 'webpage'
  status: 'pending' | 'approved' | 'rejected'
  url?: string
  original_filename?: string
  admin_notes?: string
  created_at: string
}

export default function CollegeAdminSubmissionsPage() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const [submissions, setSubmissions] = useState<Submission[]>([])
  const [knowledge, setKnowledge] = useState<any[]>([])
  const [nextOffset, setNextOffset] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [knowledgeLoading, setKnowledgeLoading] = useState(false)
  const [filterStatus, setFilterStatus] = useState<'all' | 'pending' | 'approved' | 'rejected'>('all')
  const [view, setView] = useState<'submissions' | 'knowledge'>('submissions')
  const [editor, setEditor] = useState<Submission | null>(null)
  const [editForm, setEditForm] = useState({ title: '', description: '', url: '' })
  const [error, setError] = useState('')

  const loadSubmissions = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const { data } = await collegeAdminAPI.getSubmissions(filterStatus === 'all' ? undefined : filterStatus)
      setSubmissions(data.submissions || [])
    } catch (requestError) {
      console.error(requestError)
      setError('College submissions could not be loaded.')
    } finally {
      setLoading(false)
    }
  }, [filterStatus])

  const loadKnowledge = async (reset = false) => {
    setKnowledgeLoading(true)
    setError('')
    try {
      const { data } = await collegeAdminAPI.getKnowledge(reset ? null : nextOffset)
      setKnowledge(current => reset ? data.points || [] : [...current, ...(data.points || [])])
      setNextOffset(data.next_offset || null)
    } catch (requestError) {
      console.error(requestError)
      setError('Approved college knowledge could not be loaded.')
    } finally {
      setKnowledgeLoading(false)
    }
  }

  useEffect(() => {
    if (user?.role !== 'college_admin') {
      navigate('/chat', { replace: true })
      return
    }
    if (view === 'submissions') void loadSubmissions()
    else void loadKnowledge(true)
  }, [user?.role, navigate, view, loadSubmissions])

  const openEditor = (submission: Submission) => {
    setEditor(submission)
    setEditForm({
      title: submission.title,
      description: submission.description,
      url: submission.url || '',
    })
  }

  const saveSubmission = async (event: React.FormEvent) => {
    event.preventDefault()
    if (!editor) return
    try {
      await collegeAdminAPI.updateSubmission(editor.id, {
        ...editForm,
        url: editor.data_type === 'webpage' ? editForm.url : undefined,
      })
      setEditor(null)
      await loadSubmissions()
    } catch (requestError: any) {
      console.error(requestError)
      setError(requestError.response?.data?.detail || 'Submission could not be updated.')
    }
  }

  const deleteSubmission = async (submission: Submission) => {
    if (!window.confirm(`Remove "${submission.title}" from your college submissions?`)) return
    try {
      await collegeAdminAPI.deleteSubmission(submission.id)
      await loadSubmissions()
    } catch (requestError: any) {
      console.error(requestError)
      setError(requestError.response?.data?.detail || 'Submission could not be removed.')
    }
  }

  const statusIcon = (status: string) => {
    if (status === 'approved') return <CheckCircle className="h-4 w-4 text-emerald-600" />
    if (status === 'rejected') return <XCircle className="h-4 w-4 text-red-600" />
    return <Clock className="h-4 w-4 text-amber-600" />
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white px-4 py-4 sm:px-6">
        <div className="mx-auto flex max-w-7xl items-center gap-4">
          <button onClick={() => navigate('/college-admin/dashboard')} className="icon-button" aria-label="Back to dashboard">
            <ArrowLeft className="h-4 w-4" />
          </button>
          <div>
            <p className="eyebrow">College workspace</p>
            <h1 className="font-display text-xl font-bold text-slate-950">College data</h1>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-7 sm:px-6 lg:px-8">
        <div className="mb-6 flex flex-wrap gap-2">
          <button onClick={() => setView('submissions')} className={view === 'submissions' ? 'btn-primary' : 'btn-secondary'}>
            My college submissions
          </button>
          <button onClick={() => setView('knowledge')} className={view === 'knowledge' ? 'btn-primary' : 'btn-secondary'}>
            <Database className="h-4 w-4" /> Approved knowledge
          </button>
          <button onClick={() => navigate('/college-admin/upload')} className="btn-secondary ml-auto">
            Submit new information
          </button>
        </div>

        {error && <div role="alert" className="mb-5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">{error}</div>}

        {view === 'submissions' ? (
          <>
            <div className="mb-5 flex flex-wrap gap-2">
              {(['all', 'pending', 'approved', 'rejected'] as const).map(status => (
                <button key={status} onClick={() => setFilterStatus(status)} className={`rounded-xl px-4 py-2 text-sm font-medium ${filterStatus === status ? 'bg-primary-700 text-white' : 'border border-slate-200 bg-white text-slate-600 hover:bg-slate-50'}`}>
                  {status.charAt(0).toUpperCase() + status.slice(1)}
                </button>
              ))}
            </div>
            {loading ? (
              <div className="card p-8 text-center text-sm text-slate-500">Loading submissions…</div>
            ) : submissions.length === 0 ? (
              <div className="card p-8 text-center text-sm text-slate-500">No submissions in this category.</div>
            ) : (
              <div className="space-y-3">
                {submissions.map(submission => {
                  const canManage = submission.status === 'pending' || submission.status === 'rejected'
                  return (
                    <article key={submission.id} className="card p-5">
                      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
                        <div className="flex min-w-0 gap-3">
                          {submission.data_type === 'document' ? <FileText className="mt-1 h-5 w-5 shrink-0 text-blue-700" /> : <Globe className="mt-1 h-5 w-5 shrink-0 text-emerald-700" />}
                          <div className="min-w-0">
                            <h2 className="font-semibold text-slate-900">{submission.title}</h2>
                            <p className="mt-1 whitespace-pre-wrap text-sm text-slate-600">{submission.description}</p>
                            <p className="mt-2 break-all text-xs text-slate-500">{submission.url || submission.original_filename}</p>
                            {submission.admin_notes && <p className="mt-3 rounded-lg bg-slate-50 p-3 text-sm text-slate-600">Admin note: {submission.admin_notes}</p>}
                            <p className="mt-3 text-xs text-slate-400">{new Date(submission.created_at).toLocaleString()}</p>
                          </div>
                        </div>
                        <div className="flex shrink-0 items-center gap-2">
                          {statusIcon(submission.status)}
                          <span className={`status-pill status-${submission.status}`}>{submission.status}</span>
                          {canManage && (
                            <>
                              <button onClick={() => openEditor(submission)} className="icon-button" aria-label="Edit submission"><Pencil className="h-4 w-4" /></button>
                              <button onClick={() => void deleteSubmission(submission)} className="icon-button !text-red-700" aria-label="Delete submission"><Trash2 className="h-4 w-4" /></button>
                            </>
                          )}
                        </div>
                      </div>
                      {submission.status === 'approved' && <p className="mt-4 text-xs text-emerald-700">Approved and available to Arambh. Submit a new version to change this information; it will be reviewed before indexing.</p>}
                    </article>
                  )
                })}
              </div>
            )}
          </>
        ) : (
          <>
            <div className="mb-4 rounded-xl border border-blue-100 bg-blue-50 px-4 py-3 text-sm text-blue-900">
              These indexed entries are limited to your assigned college. To update information, submit a new version for admin review; college admins cannot edit or remove approved RAG content directly.
            </div>
            {knowledgeLoading && knowledge.length === 0 ? (
              <div className="card p-8 text-center text-sm text-slate-500">Loading approved data…</div>
            ) : knowledge.length === 0 ? (
              <div className="card p-8 text-center text-sm text-slate-500">No approved knowledge has been indexed for this college yet.</div>
            ) : (
              <div className="space-y-3">
                {knowledge.map(point => (
                  <article key={point.id} className="card p-4 sm:p-5">
                    {point.payload?.source_url
                      ? <a href={point.payload.source_url} target="_blank" rel="noopener noreferrer" className="mb-2 block break-all text-xs font-medium text-primary-700 hover:underline">{point.payload.source_url}</a>
                      : <p className="mb-2 break-all text-xs font-medium text-slate-500">{point.payload?.source_file || 'College source'}</p>}
                    <p className="whitespace-pre-wrap break-words text-sm leading-6 text-slate-700">{point.payload?.text}</p>
                  </article>
                ))}
              </div>
            )}
            {nextOffset && <div className="mt-5 text-center"><button onClick={() => void loadKnowledge()} disabled={knowledgeLoading} className="btn-secondary">{knowledgeLoading ? 'Loading…' : 'Load more'}</button></div>}
          </>
        )}
      </main>

      {editor && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4">
          <form onSubmit={saveSubmission} className="w-full max-w-lg rounded-2xl bg-white p-5 shadow-xl sm:p-6">
            <h2 className="font-display text-xl font-bold text-slate-950">Update submission</h2>
            <p className="mb-5 mt-1 text-sm text-slate-500">Your changes will return the submission to the admin approval queue.</p>
            <label className="mb-4 block text-sm font-semibold text-slate-700">Title
              <input required value={editForm.title} onChange={event => setEditForm({ ...editForm, title: event.target.value })} className="input-field mt-2" />
            </label>
            <label className="mb-4 block text-sm font-semibold text-slate-700">Description
              <textarea required rows={4} value={editForm.description} onChange={event => setEditForm({ ...editForm, description: event.target.value })} className="input-field mt-2" />
            </label>
            {editor.data_type === 'webpage' && (
              <label className="mb-4 block text-sm font-semibold text-slate-700">Source URL
                <input required type="url" value={editForm.url} onChange={event => setEditForm({ ...editForm, url: event.target.value })} className="input-field mt-2" />
              </label>
            )}
            <div className="mt-6 flex justify-end gap-3">
              <button type="button" onClick={() => setEditor(null)} className="btn-secondary">Cancel</button>
              <button type="submit" className="btn-primary">Save for review</button>
            </div>
          </form>
        </div>
      )}
    </div>
  )
}
