import { Fragment, useEffect, useMemo, useState } from 'react'
import { getMyApplications, withdrawApplication, updateApplication, downloadApplicationCV } from '../../api/applications'
import Loading from '../../components/common/Loading'
import ErrorMessage from '../../components/common/ErrorMessage'
import StatusBadge from '../../components/common/StatusBadge'
import ApplicationTimeline from '../../components/common/ApplicationTimeline'
import CVPreviewModal from '../../components/common/CVPreviewModal'
import Modal from '../../components/common/Modal'
import EmptyState from '../../components/common/EmptyState'
import toast from 'react-hot-toast'
import { FileText, Trash2, Edit2, Download, Eye, ChevronDown, ChevronUp, Search, X, Briefcase } from 'lucide-react'
import { downloadBlob } from '../../utils/download'

const STATUS_TABS = [
  { value: 'all', label: 'All' },
  { value: 'pending', label: 'Pending' },
  { value: 'reviewing', label: 'Reviewing' },
  { value: 'accepted', label: 'Accepted' },
  { value: 'rejected', label: 'Declined' },
]

function formatDate(d) {
  if (!d) return 'N/A'
  return new Date(d).toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' })
}

export default function MyApplications() {
  const [apps, setApps] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [editModal, setEditModal] = useState(null)
  const [coverLetter, setCoverLetter] = useState('')
  const [saving, setSaving] = useState(false)
  const [downloadingId, setDownloadingId] = useState(null)
  const [previewApp, setPreviewApp] = useState(null)
  const [expandedId, setExpandedId] = useState(null)

  // Filters
  const [statusFilter, setStatusFilter] = useState('all')
  const [query, setQuery] = useState('')

  const load = async () => {
    setLoading(true)
    setError('')
    try {
      const res = await getMyApplications(0, 50)
      setApps(res.data)
      if (res.data?.length > 0) {
        setExpandedId(res.data[0].id) // expand first by default
      }
    } catch {
      setError('Failed to load applications.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() }, [])

  const handleWithdraw = async (id) => {
    if (!confirm('Withdraw this application?')) return
    try {
      await withdrawApplication(id)
      toast.success('Application withdrawn.')
      load()
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to withdraw.')
    }
  }

  const handleEdit = async () => {
    setSaving(true)
    try {
      await updateApplication(editModal.id, { cover_letter: coverLetter })
      toast.success('Cover letter updated.')
      setEditModal(null)
      load()
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Update failed.')
    } finally {
      setSaving(false)
    }
  }

  const handleDownloadCV = async (app) => {
    setDownloadingId(app.id)
    try {
      const res = await downloadApplicationCV(app.id)
      downloadBlob(res.data, app.cv_filename || `application_${app.id.slice(-6)}_cv.pdf`)
      toast.success('CV downloaded.')
    } catch {
      toast.error('Failed to download CV file.')
    } finally {
      setDownloadingId(null)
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
        (a.job_title || '').toLowerCase().includes(q) ||
        (a.company_name || '').toLowerCase().includes(q)
      )
    })
  }, [apps, statusFilter, query])

  if (loading) return <Loading />
  if (error) return <ErrorMessage message={error} onRetry={load} />

  return (
    <div className="space-y-5">
      {/* Page header */}
      <div>
        <h1 className="page-title">My Applications</h1>
        <p className="page-subtitle">Track hiring progress, view attached CVs, and manage your submissions.</p>
      </div>

      {apps.length === 0 ? (
        <div className="card">
          <EmptyState
            icon={FileText}
            title="No applications submitted yet"
            description="Discover opportunities matching your skills and experience on the job board and apply in one click."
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
                placeholder="Search position or company..."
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
                  <th className="tbl-head-cell w-8"></th>
                  <th className="tbl-head-cell">Position</th>
                  <th className="tbl-head-cell">Status</th>
                  <th className="tbl-head-cell">Applied</th>
                  <th className="tbl-head-cell">CV</th>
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
                          <button onClick={() => { setQuery(''); setStatusFilter('all') }} className="btn-secondary text-xs py-1.5 px-3">
                            Clear filters
                          </button>
                        }
                      />
                    </td>
                  </tr>
                ) : (
                  filtered.map((app) => {
                    const isExpanded = expandedId === app.id
                    return (
                      <Fragment key={app.id}>
                        <tr className="tbl-row">
                          <td className="tbl-cell">
                            <button
                              onClick={() => setExpandedId(isExpanded ? null : app.id)}
                              className="icon-btn w-7 h-7"
                              title={isExpanded ? 'Collapse timeline' : 'Expand timeline'}
                              aria-label={isExpanded ? 'Collapse timeline' : 'Expand timeline'}
                              aria-expanded={isExpanded}
                            >
                              {isExpanded ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
                            </button>
                          </td>
                          <td className="tbl-cell">
                            <div className="flex items-center gap-2.5 min-w-0">
                              <div className="w-8 h-8 rounded-lg bg-indigo-50 border border-indigo-100 flex items-center justify-center text-indigo-600 shrink-0">
                                <Briefcase className="w-3.5 h-3.5" />
                              </div>
                              <div className="min-w-0">
                                <div className="font-semibold text-slate-800 text-[13px] truncate max-w-[220px]" title={app.job_title}>
                                  {app.job_title || `Job Offer #${app.job_offer_id?.slice(-8)}`}
                                </div>
                                {app.company_name && (
                                  <div className="text-[11px] text-slate-500 truncate max-w-[220px]" title={app.company_name}>
                                    {app.company_name}
                                  </div>
                                )}
                              </div>
                            </div>
                          </td>
                          <td className="tbl-cell"><StatusBadge status={app.status} /></td>
                          <td className="tbl-cell text-xs text-slate-500 tabular-nums whitespace-nowrap">{formatDate(app.applied_at)}</td>
                          <td className="tbl-cell">
                            {app.cv_filename ? (
                              <button
                                onClick={() => setPreviewApp(app)}
                                className="inline-flex items-center gap-1.5 text-xs text-indigo-700 bg-indigo-50 hover:bg-indigo-100 px-2 py-1 rounded-md truncate max-w-[150px] transition-colors"
                                title="Preview CV"
                              >
                                <Eye className="w-3.5 h-3.5 shrink-0" />
                                <span className="truncate font-mono">{app.cv_filename}</span>
                              </button>
                            ) : (
                              <span className="text-xs text-slate-500">—</span>
                            )}
                          </td>
                          <td className="tbl-cell">
                            <div className="flex items-center justify-end gap-1">
                              {app.cv_filename && (
                                <button
                                  onClick={() => handleDownloadCV(app)}
                                  disabled={downloadingId === app.id}
                                  className="icon-btn w-7 h-7"
                                  title="Download CV"
                                  aria-label="Download CV"
                                >
                                  <Download className="w-3.5 h-3.5" />
                                </button>
                              )}
                              {app.status === 'pending' && (
                                <button
                                  onClick={() => { setEditModal(app); setCoverLetter(app.cover_letter || '') }}
                                  className="icon-btn w-7 h-7"
                                  title="Edit cover letter"
                                  aria-label="Edit cover letter"
                                >
                                  <Edit2 className="w-3.5 h-3.5" />
                                </button>
                              )}
                              <button
                                onClick={() => handleWithdraw(app.id)}
                                className="icon-btn w-7 h-7 hover:text-rose-600 hover:bg-rose-50"
                                title="Withdraw application"
                                aria-label="Withdraw application"
                              >
                                <Trash2 className="w-3.5 h-3.5" />
                              </button>
                            </div>
                          </td>
                        </tr>

                        {/* Expandable timeline row */}
                        {isExpanded && (
                          <tr className="bg-slate-50/60">
                            <td colSpan={6} className="px-4 py-4 border-b border-slate-100">
                              <div className="rounded-lg border border-slate-200 bg-white p-4">
                                <p className="section-label mb-3">Hiring Pipeline Progression</p>
                                <ApplicationTimeline
                                  status={app.status}
                                  appliedAt={app.applied_at}
                                  updatedAt={app.updated_at}
                                />
                                {app.cover_letter && (
                                  <div className="mt-4 pt-4 border-t border-slate-100">
                                    <p className="section-label mb-1.5">Your Submitted Cover Letter</p>
                                    <p className="text-xs text-slate-600 bg-slate-50 p-3 rounded-lg border border-slate-200 whitespace-pre-wrap leading-relaxed">
                                      {app.cover_letter}
                                    </p>
                                  </div>
                                )}
                              </div>
                            </td>
                          </tr>
                        )}
                      </Fragment>
                    )
                  })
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

      {/* Edit Cover Letter Modal */}
      {editModal && (
        <Modal
          title="Edit Cover Letter"
          subtitle={editModal.job_title || 'Application'}
          onClose={() => setEditModal(null)}
          footer={
            <div className="flex justify-end gap-3">
              <button className="btn-secondary" onClick={() => setEditModal(null)}>Cancel</button>
              <button className="btn-primary" onClick={handleEdit} disabled={saving}>
                {saving ? 'Saving...' : 'Save Changes'}
              </button>
            </div>
          }
        >
          <textarea
            className="input-field min-h-[160px] resize-y"
            value={coverLetter}
            onChange={e => setCoverLetter(e.target.value)}
            placeholder="Introduce yourself to the hiring manager..."
          />
        </Modal>
      )}

      {/* In-Browser PDF Preview Modal */}
      {previewApp && (
        <CVPreviewModal
          application={previewApp}
          onClose={() => setPreviewApp(null)}
        />
      )}
    </div>
  )
}
