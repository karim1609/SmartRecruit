import { useEffect, useState } from 'react'
import { getReceivedApplications, updateApplication } from '../../api/applications'
import Loading from '../../components/common/Loading'
import ErrorMessage from '../../components/common/ErrorMessage'
import StatusBadge from '../../components/common/StatusBadge'
import Modal from '../../components/common/Modal'
import toast from 'react-hot-toast'
import { FileText } from 'lucide-react'

export default function AdminApplications() {
  const [apps, setApps] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [selected, setSelected] = useState(null)
  const [updating, setUpdating] = useState(false)

  const load = async () => {
    setLoading(true)
    setError('')
    try {
      const res = await getReceivedApplications(0, 100)
      setApps(res.data)
    } catch {
      setError('Failed to load applications.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() }, [])

  const handleStatus = async (id, status) => {
    setUpdating(true)
    try {
      await updateApplication(id, { status })
      toast.success('Status updated.')
      setSelected(null)
      load()
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed.')
    } finally {
      setUpdating(false)
    }
  }

  if (loading) return <Loading />
  if (error) return <ErrorMessage message={error} onRetry={load} />

  return (
    <div>
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-slate-800">Applications</h1>
        <p className="text-slate-500 text-sm mt-1">Review all applications across the platform.</p>
      </div>

      {apps.length === 0 ? (
        <div className="text-center py-16 text-slate-400">
          <FileText className="w-10 h-10 mx-auto mb-3 opacity-40" />
          <p>No applications.</p>
        </div>
      ) : (
        <div className="card overflow-hidden">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 border-b border-slate-200">
              <tr>
                <th className="text-left px-4 py-3 text-xs font-semibold text-slate-500 uppercase">Candidate</th>
                <th className="text-left px-4 py-3 text-xs font-semibold text-slate-500 uppercase">Job Position</th>
                <th className="text-left px-4 py-3 text-xs font-semibold text-slate-500 uppercase">Status</th>
                <th className="text-left px-4 py-3 text-xs font-semibold text-slate-500 uppercase">Applied</th>
                <th className="text-left px-4 py-3 text-xs font-semibold text-slate-500 uppercase">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {apps.map(app => (
                <tr key={app.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3">
                    <div className="font-semibold text-slate-800 text-xs">{app.candidate_name || `Applicant #${app.candidate_id?.slice(-6)}`}</div>
                    {app.candidate_email && <div className="text-[11px] text-slate-400 font-mono">{app.candidate_email}</div>}
                  </td>
                  <td className="px-4 py-3">
                    <div className="font-semibold text-slate-800 text-xs">{app.job_title || `Job #${app.job_offer_id?.slice(-6)}`}</div>
                    {app.company_name && <div className="text-[11px] text-slate-500">{app.company_name}</div>}
                  </td>
                  <td className="px-4 py-3"><StatusBadge status={app.status} /></td>
                  <td className="px-4 py-3 text-xs text-slate-400">{app.applied_at ? new Date(app.applied_at).toLocaleDateString() : '—'}</td>
                  <td className="px-4 py-3">
                    <button onClick={() => setSelected(app)} className="text-indigo-600 text-xs font-medium hover:underline">
                      Review
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {selected && (
        <Modal title="Review Application" onClose={() => setSelected(null)} size="lg">
          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-3 text-sm">
              <div><p className="text-xs text-slate-400 uppercase font-semibold mb-0.5">Application ID</p><p className="font-mono text-xs">{selected.id}</p></div>
              <div><p className="text-xs text-slate-400 uppercase font-semibold mb-0.5">Candidate ID</p><p className="font-mono text-xs">{selected.candidate_id}</p></div>
              <div><p className="text-xs text-slate-400 uppercase font-semibold mb-0.5">Status</p><StatusBadge status={selected.status} /></div>
              <div><p className="text-xs text-slate-400 uppercase font-semibold mb-0.5">Applied</p><p className="text-xs">{selected.applied_at ? new Date(selected.applied_at).toLocaleString() : '—'}</p></div>
            </div>
            {selected.cover_letter && (
              <div>
                <p className="text-xs text-slate-400 uppercase font-semibold mb-1">Cover Letter</p>
                <div className="bg-slate-50 rounded-lg p-3 text-sm text-slate-700 max-h-40 overflow-y-auto">{selected.cover_letter}</div>
              </div>
            )}
            <div>
              <p className="text-xs text-slate-400 uppercase font-semibold mb-2">Update Status</p>
              <div className="flex flex-wrap gap-2">
                {['pending', 'reviewing', 'accepted', 'rejected'].map(s => (
                  <button key={s} disabled={selected.status === s || updating}
                    onClick={() => handleStatus(selected.id, s)}
                    className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors disabled:opacity-40
                      ${selected.status === s ? 'bg-indigo-600 text-white border-indigo-600' : 'bg-white text-slate-700 border-slate-300 hover:bg-slate-50'}`}
                  >
                    {s.charAt(0).toUpperCase() + s.slice(1)}
                  </button>
                ))}
              </div>
            </div>
          </div>
        </Modal>
      )}
    </div>
  )
}

