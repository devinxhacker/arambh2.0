import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowLeft, Upload, FileText, Globe } from 'lucide-react'
import { useAuth } from '../hooks/useAuth'

export default function CollegeAdminUploadPage() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const [dataType, setDataType] = useState<'document' | 'webpage'>('document')
  const [file, setFile] = useState<File | null>(null)
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [url, setUrl] = useState('')
  const [loading, setLoading] = useState(false)
  const [message, setMessage] = useState('')

  const handleSubmit = async () => {
    if (!title || !description) {
      setMessage('Please fill in all required fields')
      return
    }

    if (dataType === 'document' && !file) {
      setMessage('Please upload a file')
      return
    }

    if (dataType === 'webpage' && !url) {
      setMessage('Please enter a URL')
      return
    }

    setLoading(true)
    try {
      const formData = new FormData()
      formData.append('data_type', dataType)
      formData.append('title', title)
      formData.append('description', description)

      if (dataType === 'document' && file) {
        formData.append('file', file)
      } else if (dataType === 'webpage') {
        formData.append('url', url)
      }

      const response = await fetch('/api/college-admin/upload-data', {
        method: 'POST',
        headers: { Authorization: `Bearer ${localStorage.getItem('token')}` },
        body: formData,
      })

      if (response.ok) {
        setMessage('Data submitted for approval successfully!')
        setTitle('')
        setDescription('')
        setFile(null)
        setUrl('')
        setTimeout(() => navigate('/college-admin/dashboard'), 2000)
      } else {
        setMessage('Failed to submit data')
      }
    } catch (error) {
      console.error(error)
      setMessage('Error submitting data')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-slate-50">
      {/* Header */}
      <header className="bg-white border-b border-slate-200 px-6 py-4">
        <div className="max-w-2xl mx-auto flex items-center gap-4">
          <button
            onClick={() => navigate('/college-admin/dashboard')}
            className="p-2 hover:bg-slate-100 rounded-lg transition-colors"
          >
            <ArrowLeft className="w-5 h-5 text-slate-600" />
          </button>
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Upload Data</h1>
            <p className="text-sm text-slate-500 mt-1">Submit documents or web pages for admin review</p>
          </div>
        </div>
      </header>

      {/* Content */}
      <main className="max-w-2xl mx-auto px-6 py-8">
        <div className="bg-white border border-slate-200 rounded-lg p-8">
          {/* Data Type Selection */}
          <div className="mb-8">
            <label className="block text-sm font-semibold text-slate-700 mb-3">Type</label>
            <div className="flex gap-4">
              <button
                onClick={() => setDataType('document')}
                className={`flex-1 flex items-center gap-3 p-4 border rounded-lg transition-all ${
                  dataType === 'document'
                    ? 'border-primary-600 bg-primary-50'
                    : 'border-slate-200 hover:border-slate-300'
                }`}
              >
                <FileText className="w-5 h-5" />
                <div className="text-left">
                  <p className="font-medium text-slate-900">Document</p>
                  <p className="text-xs text-slate-500">PDF, Word, etc.</p>
                </div>
              </button>

              <button
                onClick={() => setDataType('webpage')}
                className={`flex-1 flex items-center gap-3 p-4 border rounded-lg transition-all ${
                  dataType === 'webpage'
                    ? 'border-primary-600 bg-primary-50'
                    : 'border-slate-200 hover:border-slate-300'
                }`}
              >
                <Globe className="w-5 h-5" />
                <div className="text-left">
                  <p className="font-medium text-slate-900">Web Page</p>
                  <p className="text-xs text-slate-500">URL to webpage</p>
                </div>
              </button>
            </div>
          </div>

          {/* Title */}
          <div className="mb-6">
            <label className="block text-sm font-semibold text-slate-700 mb-2">Title *</label>
            <input
              type="text"
              value={title}
              onChange={e => setTitle(e.target.value)}
              placeholder="e.g., 2024 Placements Report"
              className="w-full px-4 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
            />
          </div>

          {/* Description */}
          <div className="mb-6">
            <label className="block text-sm font-semibold text-slate-700 mb-2">Description *</label>
            <textarea
              value={description}
              onChange={e => setDescription(e.target.value)}
              placeholder="Describe what this document/page contains..."
              rows={4}
              className="w-full px-4 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
            />
          </div>

          {/* File or URL */}
          {dataType === 'document' ? (
            <div className="mb-6">
              <label className="block text-sm font-semibold text-slate-700 mb-2">File *</label>
              <div className="border-2 border-dashed border-slate-300 rounded-lg p-6 text-center">
                <input
                  type="file"
                  onChange={e => setFile(e.target.files?.[0] || null)}
                  className="hidden"
                  id="file-input"
                  accept=".pdf,.doc,.docx,.ppt,.pptx"
                />
                <label htmlFor="file-input" className="cursor-pointer block">
                  <Upload className="w-8 h-8 text-slate-400 mx-auto mb-2" />
                  <p className="text-sm font-medium text-slate-700">
                    {file ? file.name : 'Click to upload or drag and drop'}
                  </p>
                  <p className="text-xs text-slate-500 mt-1">PDF, Word, PowerPoint up to 50MB</p>
                </label>
              </div>
            </div>
          ) : (
            <div className="mb-6">
              <label className="block text-sm font-semibold text-slate-700 mb-2">URL *</label>
              <input
                type="url"
                value={url}
                onChange={e => setUrl(e.target.value)}
                placeholder="https://example.com/page"
                className="w-full px-4 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
              />
            </div>
          )}

          {/* Message */}
          {message && (
            <div className={`mb-6 p-4 rounded-lg text-sm font-medium ${
              message.includes('successfully')
                ? 'bg-green-50 text-green-700'
                : 'bg-red-50 text-red-700'
            }`}>
              {message}
            </div>
          )}

          {/* Submit */}
          <div className="flex gap-3">
            <button
              onClick={() => navigate('/college-admin/dashboard')}
              className="flex-1 px-4 py-3 border border-slate-300 text-slate-700 rounded-lg hover:bg-slate-50 transition-colors font-medium"
            >
              Cancel
            </button>
            <button
              onClick={handleSubmit}
              disabled={loading}
              className="flex-1 px-4 py-3 bg-primary-600 text-white rounded-lg hover:bg-primary-700 disabled:bg-slate-300 transition-colors font-medium"
            >
              {loading ? 'Submitting...' : 'Submit for Approval'}
            </button>
          </div>
        </div>
      </main>
    </div>
  )
}
