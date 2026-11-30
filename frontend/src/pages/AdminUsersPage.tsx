import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowLeft, Plus, Search, ShieldCheck, UserRound, UserRoundCog, UserX, X } from 'lucide-react'
import { useAuth } from '../hooks/useAuth'
import { adminAPI } from '../services/api'

type UserRole = 'user' | 'college_admin' | 'admin' | 'superadmin'

interface UserRecord {
  id: string
  _id?: string
  name: string
  email: string
  role: UserRole | string
  college_id?: string | null
  college_name?: string
  is_active?: boolean
  created_at?: string
}

interface CollegeRecord {
  id?: string
  _id?: string
  name: string
}

interface UserForm {
  id?: string
  name: string
  email: string
  password: string
  role: UserRole
  college_id: string
  is_active: boolean
}

const emptyForm = (): UserForm => ({
  name: '',
  email: '',
  password: '',
  role: 'user',
  college_id: '',
  is_active: true,
})

export default function AdminUsersPage() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const [users, setUsers] = useState<UserRecord[]>([])
  const [colleges, setColleges] = useState<CollegeRecord[]>([])
  const [totalUsers, setTotalUsers] = useState(0)
  const [page, setPage] = useState(0)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [search, setSearch] = useState('')
  const [error, setError] = useState('')
  const [editor, setEditor] = useState<UserForm | null>(null)

  const loadData = useCallback(async (pageIndex = page) => {
    setLoading(true)
    setError('')
    try {
      const [usersResponse, collegesResponse] = await Promise.all([
        adminAPI.getUsers(pageIndex * 100, 100),
        adminAPI.getColleges(),
      ])
      setUsers(usersResponse.data.users || [])
      setTotalUsers(usersResponse.data.total || 0)
      setColleges(collegesResponse.data.colleges || [])
    } catch (requestError) {
      console.error(requestError)
      setError('Users and colleges could not be loaded. Please retry.')
    } finally {
      setLoading(false)
    }
  }, [page])

  useEffect(() => {
    if (user?.role !== 'admin' && user?.role !== 'superadmin') {
      navigate('/chat', { replace: true })
      return
    }
    void loadData()
  }, [user?.role, navigate, loadData])

  const editUser = (record: UserRecord) => {
    setEditor({
      id: record.id || record._id,
      name: record.name || '',
      email: record.email,
      password: '',
      role: record.role === 'college_admin' || record.role === 'admin' || record.role === 'superadmin' ? record.role : 'user',
      college_id: record.college_id || '',
      is_active: record.is_active !== false,
    })
  }

  const saveUser = async (event: React.FormEvent) => {
    event.preventDefault()
    if (!editor) return
    setSaving(true)
    setError('')
    try {
      if (editor.id) {
        await adminAPI.updateUser(editor.id, {
          name: editor.name,
          email: editor.email,
          role: editor.role,
          college_id: editor.role === 'college_admin' ? editor.college_id : null,
          is_active: editor.is_active,
        })
      } else {
        await adminAPI.createUser({
          name: editor.name,
          email: editor.email,
          password: editor.password,
          role: editor.role,
          college_id: editor.role === 'college_admin' ? editor.college_id : undefined,
        })
      }
      setEditor(null)
      if (!editor.id && page !== 0) {
        setPage(0)
      } else {
        await loadData(editor.id ? page : 0)
      }
    } catch (requestError: any) {
      console.error(requestError)
      setError(requestError.response?.data?.detail || 'The user could not be saved.')
    } finally {
      setSaving(false)
    }
  }

  const deactivateUser = async (record: UserRecord) => {
    const userId = record.id || record._id
    if (!userId || !window.confirm(`Deactivate ${record.email}? They will no longer be able to sign in.`)) return
    try {
      await adminAPI.deactivateUser(userId)
      await loadData()
    } catch (requestError: any) {
      console.error(requestError)
      setError(requestError.response?.data?.detail || 'The user could not be deactivated.')
    }
  }

  const filteredUsers = users.filter(record =>
    `${record.name} ${record.email} ${record.role} ${record.college_name || ''}`
      .toLowerCase()
      .includes(search.toLowerCase()),
  )

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white px-4 py-4 sm:px-6">
        <div className="mx-auto flex max-w-7xl items-center gap-4">
          <button onClick={() => navigate('/admin/dashboard')} className="icon-button" aria-label="Back to admin dashboard">
            <ArrowLeft className="h-4 w-4" />
          </button>
          <div className="min-w-0 flex-1">
            <p className="eyebrow">Admin console</p>
            <h1 className="font-display text-xl font-bold text-slate-950">User management</h1>
          </div>
          <button onClick={() => setEditor(emptyForm())} className="btn-primary">
            <Plus className="h-4 w-4" />
            <span className="hidden sm:inline">Add user</span>
          </button>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-7 sm:px-6 lg:px-8">
        {error && (
          <div role="alert" className="mb-5 flex items-center justify-between gap-3 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
            <span>{error}</span>
            <button type="button" onClick={() => void loadData()} className="font-semibold underline">Retry</button>
          </div>
        )}

        <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-card">
          <div className="flex flex-col gap-3 border-b border-slate-100 p-4 sm:flex-row sm:items-center sm:justify-between sm:p-5">
            <div>
              <h2 className="font-semibold text-slate-900">Accounts</h2>
              <p className="mt-1 text-sm text-slate-500">{totalUsers} total accounts</p>
            </div>
            <label className="relative block sm:w-72">
              <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                value={search}
                onChange={event => setSearch(event.target.value)}
                className="input-field !py-2 !pl-9"
                placeholder="Search users or roles"
              />
            </label>
          </div>
          {loading ? (
            <p className="p-8 text-center text-sm text-slate-500">Loading users…</p>
          ) : filteredUsers.length === 0 ? (
            <p className="p-8 text-center text-sm text-slate-500">No matching users.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[720px] text-left text-sm">
                <thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-500">
                  <tr>
                    <th className="px-5 py-3">User</th>
                    <th className="px-5 py-3">Role</th>
                    <th className="px-5 py-3">College</th>
                    <th className="px-5 py-3">Status</th>
                    <th className="px-5 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {filteredUsers.map(record => (
                    <tr key={record.id || record._id} className="hover:bg-slate-50/70">
                      <td className="px-5 py-4">
                        <p className="font-semibold text-slate-900">{record.name || 'Unnamed user'}</p>
                        <p className="mt-1 text-xs text-slate-500">{record.email}</p>
                      </td>
                      <td className="px-5 py-4">
                        <span className="inline-flex items-center gap-1.5 rounded-full bg-slate-100 px-2.5 py-1 text-xs font-semibold capitalize text-slate-700">
                          {record.role === 'admin' ? <ShieldCheck className="h-3.5 w-3.5" /> : <UserRound className="h-3.5 w-3.5" />}
                          {record.role.replace('_', ' ')}
                        </span>
                      </td>
                      <td className="px-5 py-4 text-slate-600">{record.college_name || '—'}</td>
                      <td className="px-5 py-4">
                        <span className={`status-pill ${record.is_active === false ? 'status-rejected' : 'status-approved'}`}>
                          {record.is_active === false ? 'Inactive' : 'Active'}
                        </span>
                      </td>
                      <td className="px-5 py-4 text-right">
                        <button
                          onClick={() => editUser(record)}
                          disabled={record.role === 'superadmin' && user?.role !== 'superadmin'}
                          className="mr-3 inline-flex items-center gap-1.5 font-semibold text-primary-700 hover:text-primary-900 disabled:cursor-not-allowed disabled:opacity-40"
                        >
                          <UserRoundCog className="h-4 w-4" /> Edit
                        </button>
                        {record.is_active !== false && (
                          <button
                            onClick={() => void deactivateUser(record)}
                            disabled={record.role === 'superadmin' && user?.role !== 'superadmin'}
                            className="inline-flex items-center gap-1.5 font-semibold text-red-700 hover:text-red-900 disabled:cursor-not-allowed disabled:opacity-40"
                          >
                            <UserX className="h-4 w-4" /> Deactivate
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {totalUsers > 100 && (
            <div className="flex items-center justify-between border-t border-slate-100 px-5 py-3 text-sm text-slate-500">
              <span>Page {page + 1} of {Math.ceil(totalUsers / 100)}</span>
              <div className="flex gap-2">
                <button disabled={page === 0 || loading} onClick={() => setPage(current => current - 1)} className="btn-secondary !px-3 !py-1.5 disabled:opacity-40">Previous</button>
                <button disabled={(page + 1) * 100 >= totalUsers || loading} onClick={() => setPage(current => current + 1)} className="btn-secondary !px-3 !py-1.5 disabled:opacity-40">Next</button>
              </div>
            </div>
          )}
        </section>
      </main>

      {editor && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4" role="presentation">
          <form onSubmit={saveUser} className="w-full max-w-lg rounded-2xl bg-white p-5 shadow-xl sm:p-6">
            <div className="mb-5 flex items-start justify-between">
              <div>
                <p className="eyebrow">{editor.id ? 'Account settings' : 'New account'}</p>
                <h2 className="mt-1 font-display text-xl font-bold text-slate-950">{editor.id ? 'Edit user' : 'Add user'}</h2>
              </div>
              <button type="button" onClick={() => setEditor(null)} className="icon-button" aria-label="Close dialog">
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <label className="text-sm font-semibold text-slate-700">
                Full name
                <input required minLength={2} value={editor.name} onChange={event => setEditor({ ...editor, name: event.target.value })} className="input-field mt-2" />
              </label>
              <label className="text-sm font-semibold text-slate-700">
                Email
                <input required type="email" value={editor.email} onChange={event => setEditor({ ...editor, email: event.target.value })} className="input-field mt-2" />
              </label>
              {!editor.id && (
                <label className="text-sm font-semibold text-slate-700 sm:col-span-2">
                  Temporary password
                  <input required minLength={8} type="password" autoComplete="new-password" value={editor.password} onChange={event => setEditor({ ...editor, password: event.target.value })} className="input-field mt-2" />
                </label>
              )}
              <label className="text-sm font-semibold text-slate-700">
                Role
                <select value={editor.role} onChange={event => setEditor({ ...editor, role: event.target.value as UserRole })} className="input-field mt-2">
                  <option value="user">User</option>
                  <option value="college_admin">College admin</option>
                  <option value="admin">Admin</option>
                  {user?.role === 'superadmin' && <option value="superadmin">Superadmin</option>}
                </select>
              </label>
              {editor.role === 'college_admin' && (
                <label className="text-sm font-semibold text-slate-700">
                  Assigned college
                  <select required value={editor.college_id} onChange={event => setEditor({ ...editor, college_id: event.target.value })} className="input-field mt-2">
                    <option value="">Select a college</option>
                    {colleges.map(college => (
                      <option key={college.id || college._id} value={college.id || college._id}>{college.name}</option>
                    ))}
                  </select>
                </label>
              )}
              {editor.id && (
                <label className="flex items-center gap-2 text-sm font-medium text-slate-700 sm:col-span-2">
                  <input type="checkbox" checked={editor.is_active} onChange={event => setEditor({ ...editor, is_active: event.target.checked })} />
                  Account is active
                </label>
              )}
            </div>
            <div className="mt-6 flex justify-end gap-3">
              <button type="button" onClick={() => setEditor(null)} className="btn-secondary">Cancel</button>
              <button type="submit" disabled={saving} className="btn-primary">{saving ? 'Saving…' : editor.id ? 'Save changes' : 'Create user'}</button>
            </div>
          </form>
        </div>
      )}
    </div>
  )
}
