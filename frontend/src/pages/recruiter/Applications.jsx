import { useEffect, useMemo, useState } from 'react'
import { getReceivedApplications, updateApplication, downloadApplicationCV } from '../../api/applications'
import Loading from '../../components/common/Loading'
import ErrorMessage from '../../components/common/ErrorMessage'
import StatusBadge from '../../components/common/StatusBadge'
import Modal from '../../components/common/Modal'
import CVPreviewModal from '../../components/common/CVPreviewModal'
import EmptyState from '../../components/common/EmptyState'
import toast from 'react-hot-toast'
import { FileText, Download, Eye, Search, X, Users } from 'lucide-react'
import { downloadBlob } from '../../utils/download'

const STATUS_TABS = [
  { value: 'all', label: 'All' },
  { value: 'pending', label: 'Pending' },
  { value: 'reviewing', label: 'Reviewing' },
  { value: 'accepted', label: 'Accepted' },
  { value: 'rejected', label: 'Declined' },
]

const STATUS_ACTIONS = [
  { value: 'pending', label: 'Pending' },
  { value: 'reviewing', label: 'Reviewing' },
  { value: 'accepted', label: 'Accepted' },
  { value: 'rejected', label: 'Declined' },
]

function formatDate(d) {
  if (!d) return '—'
  return new Date(d).toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' })
}

export default function RecruiterApplications() {
  const [apps, setApps] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [selected, setSelected] = useState(null)
  const [updating, setUpdating] = useState(false)
  const [downloadingCV, setDownloadingCV] = useState(false)
  const [previewApp, setPreviewApp] = useState(null)

  // Filters
  const [statusFilter, setStatusFilter] = useState('all')
  const [query, setQuery] = useState('')

  const load = async () => {
    setLoading(true)
    setError('')
    try {
      const res = await getReceivedApplications(0, 50)
      setApps(res.data)
    } catch {
      setError('Failed to load applications.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() }, [])

  const handleStatusChange = async (appId, newStatus) => {
    setUpdating(true)
    try {
      await updateApplication(appId, { status: newStatus })
      toast.success('Status updated.')
      setSelected(null)
      load()
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Update failed.')
    } finally {
      setUpdating(false)
    }
  }

  const handleDownloadCV = async (app) => {
    setDownloadingCV(true)
    try {
      const res = await downloadApplicationCV(app.id)
      downloadBlob(res.data, app.cv_filename || `candidate_cv_${app.id.slice(-6)}.pdf`)
      toast.success('Candidate CV downloaded.')
    } catch {
      toast.error('Failed to download CV file.')
    } finally {
      setDownloadingCV(false)
    }
  }

  // Tab counts
  const counts = useMemo(() => {
    const c = { all: apps.length, pending: 0, reviewing: 0, accepted: 0, rejected: 0 }
    apps.forEach(a => { if (c[a.status] !== undefined) c[a.status] += 1 })
    return c
  }, [apps])

  // Combined filtering
  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase()
    return apps.filter(a => {
      if (statusFilter !== 'all' && a.status !== statusFilter) return false
      if (!q) return true
      return (
        (a.candidate_name || '').toLowerCase().includes(q) ||
        (a.candidate_email || '').toLowerCase().includes(q) ||
        (a.job_title || '').toLowerCase().includes(q) ||
        (a.company_name || '').toLowerCase().includes(q)
      )
    })
  }, [apps, statusFilter, query])

  if (loading) return <Loading />
  if (error) return <ErrorMessage message={error} onRetry={load} />

  return (
    <div>
      {/* Page header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-5">
        <div>
          <h1 className="page-title">Received Applications</h1>
          <p className="page-subtitle">Review and manage candidate applications and CVs for your job offers.</p>
        </div>
        <span className="inline-flex items-center gap-1.5 self-start sm:self-auto px-2.5 py-1 rounded-full text-xs font-semibold bg-white border border-slate-200 text-slate-600 shadow-sm">
          <Users className="w-3.5 h-3.5 text-slate-400" />
          <span className="tabular-nums">{apps.length}</span> total
        </span>
      </div>

      {apps.length === 0 ? (
        <div className="card">
          <EmptyState
            icon={FileText}
            title="No applications received yet"
            description="When candidates apply to your job offers, they'll appear here with their CVs for review."
          />
        </div>
      ) : (
        <div className="space-y-4">
          {/* Toolbar: status tabs + search */}
          <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
            <div className="flex items-center gap-1 overflow-x-auto pb-1 -mb-1" role="tablist" aria-label="Filter by status">
              {STATUS_TABS.map(tab => {
                const active = statusFilter === tab.value
                return (
                  <button
                    key={tab.value}
                    role="tab"
                    aria-selected={active}
                    onClick={() => setStatusFilter(tab.value)}
                    className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold whitespace-nowrap transition-colors ${
                      active
                        ? 'bg-indigo-600 text-white shadow-sm'
                        : 'text-slate-600 hover:bg-white hover:text-slate-900 border border-transparent hover:border-slate-200'
                    }`}
                  >
                    {tab.label}
                    <span className={`tabular-nums text-[10px] px-1.5 py-0.5 rounded-full ${active ? 'bg-white/20 text-white' : 'bg-slate-100 text-slate-500'}`}>
                      {counts[tab.value] ?? 0}
                    </span>
                  </button>
                )
              })}
            </div>

            <div className="relative w-full lg:w-72 shrink-0">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-slate-500 pointer-events-none" />
              <input
                type="text"
                value={query}
                onChange={e => setQuery(e.target.value)}
                placeholder="Search candidate or position..."
                className="input-field pl-8 pr-8 py-1.5 text-xs"
                aria-label="Search applications"
              />
              {query && (
                <button
                  onClick={() => setQuery('')}
                  className="absolute right-2 top-1/2 -translate-y-1/2 p-0.5 rounded text-slate-400 hover:text-slate-700 hover:bg-slate-100"
                  title="Clear search"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
          </div>

          {/* Table */}
          <div className="tbl-shell overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="tbl-head">
                <tr>
                  <th className="tbl-head-cell">Candidate</th>
                  <th className="tbl-head-cell">Job Position</th>
                  <th className="tbl-head-cell">Candidate CV</th>
                  <th className="tbl-head-cell">Status</th>
                  <th className="tbl-head-cell">Applied</th>
                  <th className="tbl-head-cell text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {filtered.length === 0 ? (
                  <tr>
                    <td colSpan={6}>
                      <EmptyState
                        icon={Search}
                        title="No matching applications"
                        description="Try adjusting your search or clearing the status filter."
                        action={
                          <button
                            onClick={() => { setQuery(''); setStatusFilter('all') }}
                            className="btn-secondary text-xs py-1.5 px-3"
                          >
                            Clear filters
                          </button>
                        }
                      />
                    </td>
                  </tr>
                ) : (
                  filtered.map(app => (
                    <tr key={app.id} className="tbl-row">
                      <td className="tbl-cell">
                        <div className="font-semibold text-slate-800 text-[13px] truncate max-w-[180px]" title={app.candidate_name}>
                          {app.candidate_name || `Applicant #${app.candidate_id?.slice(-6)}`}
                        </div>
                        {app.candidate_email && (
                          <div className="text-[11px] text-slate-500 font-mono truncate max-w-[180px]" title={app.candidate_email}>
                            {app.candidate_email}
                          </div>
                        )}
                      </td>
                      <td className="tbl-cell">
                        <div className="font-medium text-slate-800 text-[13px] truncate max-w-[200px]" title={app.job_title}>
                          {app.job_title || `Job #${app.job_offer_id?.slice(-6)}`}
                        </div>
                        {app.company_name && (
                          <div className="text-[11px] text-slate-500 truncate max-w-[200px]" title={app.company_name}>
                            {app.company_name}
                          </div>
                        )}
                      </td>
                      <td className="tbl-cell">
                        {app.cv_filename ? (
                          <button
                            onClick={() => setPreviewApp(app)}
                            className="inline-flex items-center gap-1.5 text-xs text-indigo-700 bg-indigo-50 hover:bg-indigo-100 px-2 py-1 rounded-md font-mono truncate max-w-[170px] transition-colors"
                            title="Quick Preview CV"
                          >
                            <Eye className="w-3.5 h-3.5 text-indigo-500 shrink-0" />
                            <span className="truncate">{app.cv_filename}</span>
                          </button>
                        ) : (
                          <span className="text-xs text-slate-500">None</span>
                        )}
                      </td>
                      <td className="tbl-cell"><StatusBadge status={app.status} /></td>
                      <td className="tbl-cell text-xs text-slate-500 tabular-nums whitespace-nowrap">{formatDate(app.applied_at)}</td>
                      <td className="tbl-cell">
                        <div className="flex items-center justify-end gap-1.5">
                          <button
                            onClick={() => setSelected(app)}
                            className="text-indigo-600 text-xs font-semibold hover:text-indigo-800 hover:underline px-1.5 py-1"
                            title="Review application"
                          >
                            Review
                          </button>
                          {app.cv_filename && (
                            <button
                              onClick={() => setPreviewApp(app)}
                              className="icon-btn w-7 h-7"
                              title="Preview CV"
                              aria-label="Preview CV"
                            >
                              <Eye className="w-3.5 h-3.5" />
                            </button>
                          )}
                          {app.cv_filename && (
                            <button
                              onClick={() => handleDownloadCV(app)}
                              disabled={downloadingCV}
                              className="icon-btn w-7 h-7"
                              title="Download CV"
                              aria-label="Download CV"
                            >
                              <Download className="w-3.5 h-3.5" />
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          {filtered.length > 0 && (
            <p className="text-[11px] text-slate-500 px-1">
              Showing <span className="font-semibold tabular-nums">{filtered.length}</span> of <span className="font-semibold tabular-nums">{apps.length}</span> applications
            </p>
          )}
        </div>
      )}

      {/* Review application modal */}
      {selected && (
        <Modal
          title="Review Application"
          subtitle={selected.job_title || 'Application'}
          onClose={() => setSelected(null)}
          size="xl"
          footer={
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <p className="section-label">Update Status</p>
              <div className="flex flex-wrap gap-2">
                {STATUS_ACTIONS.map(s => (
                  <button
                    key={s.value}
                    disabled={selected.status === s.value || updating}
                    onClick={() => handleStatusChange(selected.id, s.value)}
                    className={`px-3 py-1.5 rounded-lg text-xs font-semibold border transition-colors disabled:opacity-40 disabled:cursor-not-allowed
                      ${selected.status === s.value
                        ? 'bg-indigo-600 text-white border-indigo-600'
                        : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50 hover:border-slate-300'
                      }`}
                  >
                    {s.label}
                  </button>
                ))}
              </div>
            </div>
          }
        >
          <div className="space-y-4">
            {/* Metadata grid */}
            <div className="grid grid-cols-2 gap-3 text-sm bg-slate-50 p-3.5 rounded-lg border border-slate-200">
              <div className="min-w-0">
                <p className="section-label mb-1">Candidate</p>
                <p className="font-semibold text-slate-800 text-sm truncate">{selected.candidate_name || 'Anonymous Applicant'}</p>
                <p className="font-mono text-xs text-slate-500 truncate">{selected.candidate_email || `ID: ${selected.candidate_id}`}</p>
              </div>
              <div className="min-w-0">
                <p className="section-label mb-1">Job Position</p>
                <p className="font-semibold text-slate-800 text-sm truncate">{selected.job_title || 'Position'}</p>
                <p className="text-xs text-slate-500 truncate">{selected.company_name || `Ref: #${selected.job_offer_id?.slice(-8)}`}</p>
              </div>
              <div>
                <p className="section-label mb-1">Status</p>
                <StatusBadge status={selected.status} />
              </div>
              <div>
                <p className="section-label mb-1">Applied Date</p>
                <p className="text-slate-700 text-xs tabular-nums">
                  {selected.applied_at ? new Date(selected.applied_at).toLocaleString() : '—'}
                </p>
              </div>
            </div>

            {/* Candidate CV section */}
            <div className="bg-slate-50 border border-slate-200 rounded-lg p-3.5">
              <p className="section-label mb-2">Candidate Curriculum Vitae (CV)</p>
              {selected.cv_filename ? (
                <div className="flex items-center justify-between gap-3">
                  <div className="flex items-center gap-2 overflow-hidden min-w-0">
                    <div className="p-2 bg-indigo-50 text-indigo-600 rounded-md shrink-0">
                      <FileText className="w-4 h-4" />
                    </div>
                    <span className="text-xs font-medium text-slate-800 truncate font-mono" title={selected.cv_filename}>
                      {selected.cv_filename}
                    </span>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <button
                      onClick={() => setPreviewApp(selected)}
                      className="btn-secondary text-xs py-1.5 px-3"
                    >
                      <Eye className="w-3.5 h-3.5 text-indigo-600" />
                      Preview CV
                    </button>
                    <button
                      onClick={() => handleDownloadCV(selected)}
                      disabled={downloadingCV}
                      className="btn-primary text-xs py-1.5 px-3"
                    >
                      <Download className="w-3.5 h-3.5" />
                      {downloadingCV ? 'Downloading...' : 'Download'}
                    </button>
                  </div>
                </div>
              ) : (
                <p className="text-xs text-slate-500">No CV attached with this application.</p>
              )}
            </div>

            {/* Cover letter */}
            {selected.cover_letter && (
              <div>
                <p className="section-label mb-1.5">Cover Letter</p>
                <div className="bg-slate-50 rounded-lg p-3 text-sm text-slate-700 leading-relaxed max-h-40 overflow-y-auto border border-slate-200 whitespace-pre-wrap">
                  {selected.cover_letter}
                </div>
              </div>
            )}
          </div>
        </Modal>
      )}

      {/* In-Browser PDF CV Preview */}
      {previewApp && (
        <CVPreviewModal
          application={previewApp}
          onClose={() => setPreviewApp(null)}
        />
      )}
    </div>
  )
}
