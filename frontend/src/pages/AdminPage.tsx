import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { adminAPI } from '../services/api'
import { BarChart2, Users, FileText, Globe, Upload, Play, ArrowLeft, RefreshCw, LogOut, Database, Pencil, Trash2 } from 'lucide-react'
import { useAuthStore } from '../store/authStore'
import { useAuth } from '../hooks/useAuth'

export default function AdminPage() {
  const [tab, setTab] = useState<'stats'|'users'|'documents'|'crawl'|'knowledge'>('stats')
  const [stats, setStats] = useState<any>(null)
  const [statsLoading, setStatsLoading] = useState(true)
  const [error, setError] = useState('')
  const [users, setUsers] = useState<any[]>([])
  const [jobs, setJobs] = useState<any[]>([])
  const [documents, setDocuments] = useState<any[]>([])
  const [knowledge, setKnowledge] = useState<any[]>([])
  const [nextOffset, setNextOffset] = useState<string | null>(null)
  const [knowledgeLoading, setKnowledgeLoading] = useState(false)
  const [editingPoint, setEditingPoint] = useState<any>(null)
  const [editText, setEditText] = useState('')
  const [savingPoint, setSavingPoint] = useState(false)
  const [crawlUrl, setCrawlUrl] = useState('')
  const [uploading, setUploading] = useState(false)
  const [crawling, setCrawling] = useState(false)
  const navigate = useNavigate()
  const { user } = useAuthStore()
  const { logout } = useAuth()

  useEffect(() => {
    loadStats()
    loadCrawlerJobs()
    loadDocuments()
  }, [])

  useEffect(() => {
    if (tab === 'users') loadUsers()
  }, [tab])

  useEffect(() => {
    if (tab === 'knowledge') void loadKnowledge(true)
  }, [tab])

  const loadStats = async () => {
    setStatsLoading(true)
    setError('')
    try { const r = await adminAPI.getStats(); setStats(r.data) }
    catch (requestError) { console.error(requestError); setError('Overview data could not be loaded. Please retry.') }
    finally { setStatsLoading(false) }
  }
  const loadUsers = async () => {
    try { const r = await adminAPI.getUsers(); setUsers(r.data.users || []) }
    catch (requestError) { console.error(requestError); setError('Users could not be loaded. Please retry.') }
  }
  const loadCrawlerJobs = async () => {
    try { const r = await adminAPI.getCrawlerJobs(); setJobs(r.data) }
    catch (requestError) { console.error(requestError); setError('Crawler jobs could not be loaded. Please retry.') }
  }
  const loadDocuments = async () => {
    try { const r = await adminAPI.getDocuments(); setDocuments(r.data) }
    catch (requestError) { console.error(requestError); setError('Documents could not be loaded. Please retry.') }
  }

  const loadKnowledge = async (reset = false) => {
    setKnowledgeLoading(true)
    setError('')
    try {
      const { data } = await adminAPI.getKnowledgePoints(reset ? null : nextOffset)
      setKnowledge(current => reset ? data.points || [] : [...current, ...(data.points || [])])
      setNextOffset(data.next_offset || null)
    } catch (requestError) {
      console.error(requestError)
      setError('Indexed college data could not be loaded. Please retry.')
    } finally {
      setKnowledgeLoading(false)
    }
  }

  const saveKnowledgePoint = async () => {
    if (!editingPoint || !editText.trim()) return
    setSavingPoint(true)
    setError('')
    try {
      await adminAPI.updateKnowledgePoint(editingPoint.id, editText.trim())
      setKnowledge(current => current.map(point =>
        point.id === editingPoint.id
          ? { ...point, payload: { ...point.payload, text: editText.trim() } }
          : point,
      ))
      setEditingPoint(null)
    } catch (requestError: any) {
      console.error(requestError)
      setError(requestError.response?.data?.detail || 'Indexed data could not be updated.')
    } finally {
      setSavingPoint(false)
    }
  }

  const removeKnowledgeSource = async (payload: any) => {
    const source = payload.source_url
      ? { source_url: payload.source_url }
      : payload.source_file
        ? { source_file: payload.source_file }
        : null
    if (!source || !window.confirm(`Remove all indexed content from ${payload.source_url || payload.source_file}?`)) return
    try {
      const document = documents.find(item => item.filename === payload.source_file)
      if (document) {
        await adminAPI.deleteDocument(document._id || document.id)
        setDocuments(current => current.filter(item => item._id !== document._id))
      } else {
        await adminAPI.deleteKnowledgeSource(source)
      }
      setKnowledge(current => current.filter(point =>
        source.source_url
          ? point.payload.source_url !== source.source_url
          : point.payload.source_file !== source.source_file,
      ))
    } catch (requestError: any) {
      console.error(requestError)
      setError(requestError.response?.data?.detail || 'The source could not be removed.')
    }
  }

  const recrawlSource = async (payload: any) => {
    if (!payload.source_url) return
    setCrawling(true)
    try {
      await adminAPI.startCrawl({
        url: payload.source_url,
        college_id: payload.college_id || undefined,
        max_depth: 0,
        max_pages: 1,
      })
      setTab('crawl')
      await loadCrawlerJobs()
    } catch (requestError: any) {
      console.error(requestError)
      setError(requestError.response?.data?.detail || 'The source could not be recrawled.')
    } finally {
      setCrawling(false)
    }
  }

  const reindexSourceFile = async (payload: any) => {
    const document = documents.find(item => item.filename === payload.source_file)
    if (!document) {
      setError('The original uploaded file could not be found for reindexing.')
      return
    }
    try {
      await adminAPI.reindexDocument(document._id || document.id)
      await loadDocuments()
      await loadKnowledge(true)
    } catch (requestError: any) {
      console.error(requestError)
      setError(requestError.response?.data?.detail || 'The document could not be reindexed.')
    }
  }

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    if (!e.target.files?.[0]) return
    setUploading(true)
    const form = new FormData()
    form.append('file', e.target.files[0])
    form.append('document_type', 'general')
    setError('')
    try {
      await adminAPI.uploadDocument(form)
      await loadDocuments()
    } catch (requestError) {
      console.error(requestError)
      setError('Document upload failed. Check the file type and try again.')
    } finally {
      setUploading(false)
      e.target.value = ''
    }
  }

  const handleCrawl = async () => {
    if (!crawlUrl) return
    setCrawling(true)
    setError('')
    try {
      await adminAPI.startCrawl({ url: crawlUrl })
      await loadCrawlerJobs()
      setCrawlUrl('')
    } catch (requestError) {
      console.error(requestError)
      setError('The crawl could not be started. Check the URL and retry.')
    } finally {
      setCrawling(false)
    }
  }

  const tabs = [
    { id: 'stats', label: 'Overview', icon: BarChart2 },
    { id: 'users', label: 'Users', icon: Users },
    { id: 'documents', label: 'Documents', icon: FileText },
    { id: 'crawl', label: 'Crawler', icon: Globe },
    { id: 'knowledge', label: 'Indexed data', icon: Database },
  ] as const

  return (
    <div className="min-h-screen bg-slate-50">
      {/* Header */}
      <header className="bg-white border-b border-slate-200 px-6 py-4 flex items-center gap-4">
        <button onClick={() => navigate('/admin/dashboard')} className="p-1.5 hover:bg-slate-100 rounded-lg" aria-label="Back to admin overview">
          <ArrowLeft className="w-4 h-4 text-slate-600" />
        </button>
        <div className="min-w-0 flex-1">
          <h1 className="font-display font-bold text-slate-900">Admin Dashboard</h1>
          <p className="text-xs text-slate-500">{user?.email}</p>
        </div>
        <button
          onClick={async () => { await logout(); navigate('/login') }}
          className="btn-secondary !px-3 !py-2"
        >
          <LogOut className="h-4 w-4" />
          <span className="hidden sm:inline">Sign out</span>
        </button>
      </header>

      <div className="max-w-6xl mx-auto px-6 py-6">
        {/* Tabs */}
        <div className="mb-6 flex w-full gap-1 overflow-x-auto rounded-xl border border-slate-200 bg-white p-1 sm:w-fit">
          {tabs.map(({ id, label, icon: Icon }) => (
            <button key={id} onClick={() => setTab(id)}
              className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-colors ${tab === id ? 'bg-primary-600 text-white' : 'text-slate-600 hover:bg-slate-100'}`}>
              <Icon className="w-4 h-4" /> {label}
            </button>
          ))}
        </div>

        {error && (
          <div role="alert" className="mb-5 flex items-center justify-between gap-3 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
            <span>{error}</span>
            <button type="button" onClick={() => {
              if (tab === 'stats') void loadStats()
              else if (tab === 'users') void loadUsers()
              else if (tab === 'documents') void loadDocuments()
              else if (tab === 'knowledge') void loadKnowledge(true)
              else void loadCrawlerJobs()
            }} className="font-semibold underline underline-offset-2">Retry</button>
          </div>
        )}

        {/* Stats */}
        {tab === 'stats' && (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {[
              { label: 'Total Queries', value: stats?.total_queries, color: 'text-primary-700' },
              { label: 'Helpful Responses', value: stats?.helpful_responses, color: 'text-green-700' },
              { label: 'Total Users', value: stats?.total_users, color: 'text-violet-700' },
              { label: 'Colleges', value: stats?.total_colleges, color: 'text-saffron-600' },
            ].map(({ label, value, color }) => (
              <div key={label} className="card p-5">
                <p className="text-sm text-slate-500">{label}</p>
                <p className={`text-3xl font-display font-bold mt-1 ${color}`}>{statsLoading ? '—' : value ?? 0}</p>
              </div>
            ))}
            {!statsLoading && stats?.top_queries?.length > 0 && (
              <div className="card p-5 col-span-full">
                <h3 className="font-semibold mb-3">Top Queries</h3>
                <div className="space-y-2">
                  {stats.top_queries.slice(0, 5).map((q: any) => (
                    <div key={q._id} className="flex items-center justify-between text-sm">
                      <span className="text-slate-700 truncate">{q._id}</span>
                      <span className="text-slate-400 ml-3 shrink-0">{q.count}×</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {/* Users */}
        {tab === 'users' && (
          <div className="card overflow-hidden">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 border-b border-slate-200">
                <tr>{['Name','Email','Role','Joined'].map(h => <th key={h} className="text-left px-4 py-3 text-slate-500 font-medium text-xs">{h}</th>)}</tr>
              </thead>
              <tbody>
                {users.map((u) => (
                  <tr key={u._id} className="border-b border-slate-100 hover:bg-slate-50">
                    <td className="px-4 py-3 font-medium">{u.name}</td>
                    <td className="px-4 py-3 text-slate-500">{u.email}</td>
                    <td className="px-4 py-3">
                      <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${u.role === 'admin' ? 'bg-purple-100 text-purple-700' : 'bg-slate-100 text-slate-700'}`}>{u.role}</span>
                    </td>
                    <td className="px-4 py-3 text-slate-400">{new Date(u.created_at).toLocaleDateString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {/* Documents */}
        {tab === 'documents' && (
          <div>
            <div className="card p-4 mb-4 flex items-center gap-3">
              <label className="btn-primary flex items-center gap-2 cursor-pointer">
                <Upload className="w-4 h-4" />
                {uploading ? 'Uploading...' : 'Upload PDF / DOCX'}
                <input type="file" accept=".pdf,.docx,.txt" onChange={handleUpload} className="hidden" />
              </label>
              <p className="text-sm text-slate-500">Upload official college documents for indexing</p>
            </div>
            <div className="card overflow-hidden">
              <table className="w-full text-sm">
                <thead className="bg-slate-50 border-b border-slate-200">
                  <tr>{['Filename','Type','Status','Chunks','Uploaded','Actions'].map(h => <th key={h} className="text-left px-4 py-3 text-slate-500 font-medium text-xs">{h}</th>)}</tr>
                </thead>
                <tbody>
                  {documents.map((d) => (
                    <tr key={d._id} className="border-b border-slate-100">
                      <td className="px-4 py-3 font-medium truncate max-w-xs">{d.original_filename}</td>
                      <td className="px-4 py-3 text-slate-500">{d.document_type}</td>
                      <td className="px-4 py-3">
                        <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${
                          d.status === 'indexed' ? 'bg-green-100 text-green-700' :
                          d.status === 'failed' ? 'bg-red-100 text-red-700' :
                          'bg-yellow-100 text-yellow-700'
                        }`}>{d.status}</span>
                      </td>
                      <td className="px-4 py-3 text-slate-500">{d.chunk_count || 0}</td>
                      <td className="px-4 py-3 text-slate-400">{new Date(d.created_at).toLocaleDateString()}</td>
                      <td className="px-4 py-3">
                        <button onClick={() => void adminAPI.reindexDocument(d._id || d.id).then(loadDocuments).catch((requestError) => {
                          console.error(requestError)
                          setError('Document reindexing failed.')
                        })} className="mr-3 font-medium text-primary-700">Reindex</button>
                        <button onClick={() => {
                          if (window.confirm(`Permanently remove ${d.original_filename}?`)) {
                            void adminAPI.deleteDocument(d._id || d.id).then(loadDocuments).catch((requestError) => {
                              console.error(requestError)
                              setError('Document could not be removed.')
                            })
                          }
                        }} className="font-medium text-red-700">Remove</button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* Crawler */}
        {tab === 'crawl' && (
          <div>
            <div className="card p-4 mb-4">
              <h3 className="font-semibold mb-3">Start New Crawl</h3>
              <div className="flex gap-3">
                <input value={crawlUrl} onChange={e => setCrawlUrl(e.target.value)}
                  className="input-field flex-1" placeholder="https://coep.org.in" />
                <button onClick={handleCrawl} disabled={!crawlUrl || crawling} className="btn-primary flex items-center gap-2">
                  <Play className="w-4 h-4" />{crawling ? 'Starting...' : 'Start Crawl'}
                </button>
                <button onClick={loadCrawlerJobs} className="btn-secondary"><RefreshCw className="w-4 h-4" /></button>
              </div>
            </div>
            <div className="card overflow-hidden">
              <table className="w-full text-sm">
                <thead className="bg-slate-50 border-b border-slate-200">
                  <tr>{['URL','Status','Pages Crawled','Indexed','Started'].map(h => <th key={h} className="text-left px-4 py-3 text-slate-500 font-medium text-xs">{h}</th>)}</tr>
                </thead>
                <tbody>
                  {jobs.map((j) => (
                    <tr key={j._id} className="border-b border-slate-100">
                      <td className="px-4 py-3 truncate max-w-xs text-xs text-slate-600">{j.url}</td>
                      <td className="px-4 py-3">
                        <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${
                          j.status === 'completed' ? 'bg-green-100 text-green-700' :
                          j.status === 'completed_with_errors' ? 'bg-amber-100 text-amber-700' :
                          j.status === 'running' ? 'bg-blue-100 text-blue-700' :
                          j.status === 'failed' ? 'bg-red-100 text-red-700' : 'bg-slate-100 text-slate-700'
                        }`} title={j.error_message || undefined}>
                          {j.status === 'completed_with_errors' ? 'Partial' : j.status}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-slate-500">{j.pages_crawled}</td>
                      <td className="px-4 py-3 text-slate-500">{j.pages_indexed}</td>
                      <td className="px-4 py-3 text-slate-400 text-xs">{j.created_at ? new Date(j.created_at).toLocaleString() : '-'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {tab === 'knowledge' && (
          <section className="space-y-4">
            <div className="card flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <h2 className="font-semibold text-slate-900">Indexed knowledge chunks</h2>
                <p className="mt-1 text-sm text-slate-500">Review and edit text currently available to retrieval. Removing a source deletes all its indexed chunks.</p>
              </div>
              <button onClick={() => void loadKnowledge(true)} className="btn-secondary" disabled={knowledgeLoading}>
                <RefreshCw className={`h-4 w-4 ${knowledgeLoading ? 'animate-spin' : ''}`} /> Refresh
              </button>
            </div>
            {knowledge.length === 0 && !knowledgeLoading ? (
              <div className="card p-8 text-center text-sm text-slate-500">No indexed knowledge found.</div>
            ) : (
              <div className="space-y-3">
                {knowledge.map(point => {
                  const payload = point.payload || {}
                  return (
                    <article key={point.id} className="card p-4 sm:p-5">
                      <div className="mb-3 flex flex-wrap items-start justify-between gap-3">
                        <div className="min-w-0">
                          <p className="font-semibold text-slate-900">{payload.college_name || 'College data'}</p>
                          {payload.source_url
                            ? <a href={payload.source_url} target="_blank" rel="noopener noreferrer" className="mt-1 block break-all text-xs text-primary-700 hover:underline">{payload.source_url}</a>
                            : <p className="mt-1 break-all text-xs text-slate-500">{payload.source_file || 'Unknown source'}</p>}
                          <p className="mt-1 text-xs text-slate-400">{payload.doc_type || 'General'} · chunk {Number(payload.chunk_index || 0) + 1}</p>
                        </div>
                        <div className="flex flex-wrap gap-2">
                          <button onClick={() => { setEditingPoint(point); setEditText(payload.text || '') }} className="btn-secondary !px-3 !py-2">
                            <Pencil className="h-4 w-4" /> Edit text
                          </button>
                          {payload.source_url && (
                            <button onClick={() => void recrawlSource(payload)} disabled={crawling} className="btn-secondary !px-3 !py-2">
                              <RefreshCw className="h-4 w-4" /> Recrawl
                            </button>
                          )}
                          {!payload.source_url && payload.source_file && (
                            <button onClick={() => void reindexSourceFile(payload)} className="btn-secondary !px-3 !py-2">
                              <RefreshCw className="h-4 w-4" /> Reindex file
                            </button>
                          )}
                          <button onClick={() => void removeKnowledgeSource(payload)} className="btn-secondary !px-3 !py-2 !text-red-700">
                            <Trash2 className="h-4 w-4" /> Remove source
                          </button>
                        </div>
                      </div>
                      <p className="whitespace-pre-wrap break-words rounded-xl bg-slate-50 p-3 text-sm leading-6 text-slate-700">{payload.text || 'No extracted text'}</p>
                    </article>
                  )
                })}
              </div>
            )}
            {nextOffset && (
              <div className="text-center">
                <button onClick={() => void loadKnowledge()} disabled={knowledgeLoading} className="btn-secondary">
                  {knowledgeLoading ? 'Loading…' : 'Load more'}
                </button>
              </div>
            )}
          </section>
        )}
      </div>

      {editingPoint && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4">
          <div className="w-full max-w-2xl rounded-2xl bg-white p-5 shadow-xl sm:p-6">
            <div className="mb-4 flex items-start justify-between gap-4">
              <div>
                <h2 className="font-display text-xl font-bold text-slate-950">Edit indexed content</h2>
                <p className="mt-1 break-all text-xs text-slate-500">{editingPoint.payload?.source_url || editingPoint.payload?.source_file}</p>
              </div>
              <button onClick={() => setEditingPoint(null)} className="icon-button" aria-label="Close editor">×</button>
            </div>
            <textarea value={editText} onChange={event => setEditText(event.target.value)} rows={12} maxLength={20000} className="input-field resize-y" />
            <div className="mt-4 flex justify-end gap-3">
              <button onClick={() => setEditingPoint(null)} className="btn-secondary">Cancel</button>
              <button onClick={() => void saveKnowledgePoint()} disabled={savingPoint || !editText.trim()} className="btn-primary">
                {savingPoint ? 'Saving…' : 'Save and re-embed'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
