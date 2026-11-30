import { useEffect, useMemo, useState } from 'react'
import { getMyJobOffers, createJobOffer, updateJobOffer, deleteJobOffer } from '../../api/jobOffers'
import { getMyCompanies } from '../../api/companies'
import { getReceivedApplications } from '../../api/applications'
import Loading from '../../components/common/Loading'
import ErrorMessage from '../../components/common/ErrorMessage'
import Modal from '../../components/common/Modal'
import StatusBadge from '../../components/common/StatusBadge'
import EmptyState from '../../components/common/EmptyState'
import toast from 'react-hot-toast'
import {
  Briefcase, Plus, Pencil, Trash2, X, MapPin, Clock, Users, Building2, Tag, Calendar
} from 'lucide-react'

const emptyForm = { title: '', company_id: '', description: '', required_skills: [], min_experience: 0, location: '', status: 'open' }

function formatDate(d) {
  if (!d) return '—'
  return new Date(d).toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' })
}

export default function RecruiterJobOffers() {
  const [jobs, setJobs] = useState([])
  const [companies, setCompanies] = useState([])
  const [applicantCounts, setApplicantCounts] = useState({})
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [modal, setModal] = useState(null)
  const [form, setForm] = useState(emptyForm)
  const [skillInput, setSkillInput] = useState('')
  const [saving, setSaving] = useState(false)

  const load = async () => {
    setLoading(true)
    setError('')
    try {
      const [jobsRes, compRes] = await Promise.all([getMyJobOffers(), getMyCompanies()])
      setJobs(jobsRes.data)
      setCompanies(compRes.data)

      // Applicant counts per job (best-effort; never blocks list rendering)
      try {
        const appsRes = await getReceivedApplications(0, 500)
        const counts = {}
        ;(appsRes.data || []).forEach(a => {
          const key = a.job_offer_id
          counts[key] = (counts[key] || 0) + 1
        })
        setApplicantCounts(counts)
      } catch {
        setApplicantCounts({})
      }
    } catch {
      setError('Failed to load job offers.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() }, [])

  const companyNameById = useMemo(() => {
    const map = {}
    companies.forEach(c => { map[c.id] = c.name })
    return map
  }, [companies])

  const openCreate = () => {
    setForm({ ...emptyForm, company_id: companies[0]?.id || '' })
    setSkillInput('')
    setModal('create')
  }

  const openEdit = (j) => {
    setForm({
      title: j.title || '',
      company_id: j.company_id || '',
      description: j.description || '',
      required_skills: j.required_skills || [],
      min_experience: j.min_experience ?? 0,
      location: j.location || '',
      status: j.status || 'open',
    })
    setSkillInput('')
    setModal({ editing: j })
  }

  const addSkill = (raw) => {
    const s = (raw ?? skillInput).trim()
    if (s && !form.required_skills.includes(s)) {
      setForm({ ...form, required_skills: [...form.required_skills, s] })
    }
    setSkillInput('')
  }

  const removeSkill = (s) => setForm({ ...form, required_skills: form.required_skills.filter(x => x !== s) })

  const handleSave = async () => {
    if (!form.title.trim() || form.title.trim().length < 2) { toast.error('Title must be at least 2 characters.'); return }
    if (!form.description.trim()) { toast.error('Description is required.'); return }
    if (!form.location.trim()) { toast.error('Location is required.'); return }
    if (modal === 'create' && !form.company_id) { toast.error('Select a company first.'); return }

    setSaving(true)
    try {
      const payload = { ...form, title: form.title.trim(), location: form.location.trim(), min_experience: parseInt(form.min_experience) || 0 }
      if (modal === 'create') {
        await createJobOffer(payload)
        toast.success('Job offer created!')
      } else {
        const { company_id: _company_id, ...updatePayload } = payload
        await updateJobOffer(modal.editing.id, updatePayload)
        toast.success('Job offer updated!')
      }
      setModal(null)
      load()
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Save failed.')
    } finally {
      setSaving(false)
    }
  }

  const handleDelete = async (id) => {
    if (!confirm('Delete this job offer?')) return
    try {
      await deleteJobOffer(id)
      toast.success('Deleted.')
      load()
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Delete failed.')
    }
  }

  if (loading) return <Loading />
  if (error) return <ErrorMessage message={error} onRetry={load} />

  return (
    <div>
      {/* Page header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-5">
        <div>
          <h1 className="page-title">Job Offers</h1>
          <p className="page-subtitle">Manage your job postings, requirements, and hiring status.</p>
        </div>
        <button onClick={openCreate} className="btn-primary self-start sm:self-auto" disabled={companies.length === 0}>
          <Plus className="w-4 h-4" /> New Job Offer
        </button>
      </div>

      {companies.length === 0 && !loading && (
        <div className="flex items-center gap-2.5 bg-amber-50 border border-amber-200 text-amber-700 text-sm rounded-lg px-4 py-3 mb-4">
          <Building2 className="w-4 h-4 shrink-0" />
          <span>You need to create a company before posting job offers.</span>
        </div>
      )}

      {jobs.length === 0 ? (
        <div className="card">
          <EmptyState
            icon={Briefcase}
            title="No job offers yet"
            description="Create your first job posting to start receiving candidate applications."
            action={
              companies.length > 0 ? (
                <button onClick={openCreate} className="btn-primary text-xs py-2 px-3">
                  <Plus className="w-3.5 h-3.5" /> New Job Offer
                </button>
              ) : null
            }
          />
        </div>
      ) : (
        <>
          <p className="text-[11px] text-slate-500 mb-3 px-1">
            <span className="font-semibold tabular-nums">{jobs.length}</span> job {jobs.length === 1 ? 'offer' : 'offers'}
          </p>
          {/* Crisp job card grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {jobs.map(job => {
              const applicantCount = applicantCounts[job.id] || 0
              const skills = job.required_skills || []
              return (
                <div key={job.id} className="card p-4 flex flex-col hover:border-slate-300 transition-colors">
                  {/* Card header */}
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <h3 className="text-[15px] font-semibold text-slate-900 leading-snug truncate" title={job.title}>
                        {job.title}
                      </h3>
                      {companyNameById[job.company_id] && (
                        <p className="text-xs text-slate-500 mt-0.5 truncate flex items-center gap-1">
                          <Building2 className="w-3 h-3 shrink-0" />
                          {companyNameById[job.company_id]}
                        </p>
                      )}
                    </div>
                    <StatusBadge status={job.status} />
                  </div>

                  {/* Badge tags: location · experience · applicant count */}
                  <div className="flex flex-wrap items-center gap-1.5 mt-3">
                    <span className="chip" title="Location">
                      <MapPin className="w-3 h-3 text-slate-400" />
                      {job.location || 'Remote'}
                    </span>
                    <span className="chip" title="Minimum experience">
                      <Clock className="w-3 h-3 text-slate-400" />
                      {(job.min_experience ?? 0) === 0 ? 'No min. exp.' : `${job.min_experience}+ yrs`}
                    </span>
                    <span className="chip-brand" title="Applicants">
                      <Users className="w-3 h-3" />
                      {applicantCount} {applicantCount === 1 ? 'applicant' : 'applicants'}
                    </span>
                  </div>

                  {/* Skills */}
                  {skills.length > 0 && (
                    <div className="flex flex-wrap items-center gap-1 mt-2.5">
                      <Tag className="w-3 h-3 text-slate-400" />
                      {skills.slice(0, 4).map(s => (
                        <span key={s} className="inline-flex items-center px-1.5 py-0.5 rounded bg-slate-100 text-[11px] font-medium text-slate-600">
                          {s}
                        </span>
                      ))}
                      {skills.length > 4 && (
                        <span className="text-[11px] text-slate-500">+{skills.length - 4}</span>
                      )}
                    </div>
                  )}

                  {/* Footer */}
                  <div className="mt-auto pt-3 border-t border-slate-100 flex items-center justify-between">
                    <span className="text-[11px] text-slate-500 inline-flex items-center gap-1 tabular-nums">
                      <Calendar className="w-3 h-3" />
                      {formatDate(job.created_at)}
                    </span>
                    <div className="flex items-center gap-1">
                      <button
                        onClick={() => openEdit(job)}
                        className="icon-btn w-7 h-7 hover:text-indigo-600 hover:bg-indigo-50"
                        title="Edit job offer"
                        aria-label="Edit job offer"
                      >
                        <Pencil className="w-3.5 h-3.5" />
                      </button>
                      <button
                        onClick={() => handleDelete(job.id)}
                        className="icon-btn w-7 h-7 hover:text-rose-600 hover:bg-rose-50"
                        title="Delete job offer"
                        aria-label="Delete job offer"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                </div>
              )
            })}
          </div>
        </>
      )}

      {/* Create / Edit modal */}
      {modal && (
        <Modal
          title={modal === 'create' ? 'Create Job Offer' : 'Edit Job Offer'}
          subtitle={modal === 'create' ? 'Define role details, requirements, and skills' : modal.editing?.title}
          onClose={() => setModal(null)}
          size="xl"
          footer={
            <div className="flex justify-end gap-3">
              <button className="btn-secondary" onClick={() => setModal(null)}>Cancel</button>
              <button className="btn-primary" onClick={handleSave} disabled={saving}>
                {saving ? 'Saving...' : modal === 'create' ? 'Create Job Offer' : 'Save Changes'}
              </button>
            </div>
          }
        >
          <div className="space-y-5">
            {/* Section: Basics */}
            <fieldset className="space-y-4">
              <legend className="section-label">Basics</legend>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div className="sm:col-span-2">
                  <label className="input-label">Job Title <span className="text-rose-500">*</span></label>
                  <input
                    className="input-field"
                    value={form.title}
                    onChange={e => setForm({ ...form, title: e.target.value })}
                    placeholder="e.g. Senior Frontend Engineer"
                    maxLength={150}
                    required
                  />
                </div>
                {modal === 'create' && (
                  <div className="sm:col-span-2">
                    <label className="input-label">Company <span className="text-rose-500">*</span></label>
                    <select className="input-field" value={form.company_id} onChange={e => setForm({ ...form, company_id: e.target.value })}>
                      {companies.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
                    </select>
                  </div>
                )}
                <div className="sm:col-span-2">
                  <label className="input-label">Description <span className="text-rose-500">*</span></label>
                  <textarea
                    className="input-field min-h-[110px] resize-y"
                    value={form.description}
                    onChange={e => setForm({ ...form, description: e.target.value })}
                    placeholder="Role responsibilities, requirements, and context..."
                  />
                </div>
              </div>
            </fieldset>

            {/* Section: Requirements */}
            <fieldset className="space-y-4">
              <legend className="section-label">Requirements</legend>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div>
                  <label className="input-label">Location <span className="text-rose-500">*</span></label>
                  <input
                    className="input-field"
                    value={form.location}
                    onChange={e => setForm({ ...form, location: e.target.value })}
                    placeholder="City, Country / Remote"
                  />
                </div>
                <div>
                  <label className="input-label">Min Experience (years)</label>
                  <input
                    type="number"
                    min={0}
                    className="input-field"
                    value={form.min_experience}
                    onChange={e => setForm({ ...form, min_experience: e.target.value })}
                  />
                </div>
                <div>
                  <label className="input-label">Status</label>
                  <select className="input-field" value={form.status} onChange={e => setForm({ ...form, status: e.target.value })}>
                    <option value="open">Open</option>
                    <option value="draft">Draft</option>
                    <option value="closed">Closed</option>
                  </select>
                </div>

                {/* Tag input for required skills */}
                <div className="sm:col-span-3">
                  <label className="input-label">Required Skills</label>
                  <div className="w-full bg-white border border-slate-200 rounded-lg px-3 py-1.5 flex flex-wrap items-center gap-1.5 min-h-[42px] focus-within:border-indigo-600 focus-within:ring-2 focus-within:ring-indigo-500/15 transition-colors">
                    {form.required_skills.map(s => (
                      <span key={s} className="chip-brand">
                        {s}
                        <button
                          type="button"
                          onClick={() => removeSkill(s)}
                          className="ml-0.5 rounded hover:bg-indigo-100 text-indigo-500 hover:text-indigo-700"
                          aria-label={`Remove skill ${s}`}
                        >
                          <X className="w-3 h-3" />
                        </button>
                      </span>
                    ))}
                    <input
                      className="flex-1 min-w-[120px] bg-transparent outline-none text-sm py-0.5 placeholder-slate-400"
                      placeholder={form.required_skills.length ? 'Add another...' : 'e.g. React, TypeScript, Figma'}
                      value={skillInput}
                      onChange={e => setSkillInput(e.target.value)}
                      onKeyDown={e => {
                        if (e.key === 'Enter' || e.key === ',') { e.preventDefault(); addSkill() }
                        else if (e.key === 'Backspace' && !skillInput && form.required_skills.length) {
                          removeSkill(form.required_skills[form.required_skills.length - 1])
                        }
                      }}
                      onBlur={() => skillInput.trim() && addSkill()}
                    />
                  </div>
                  <p className="text-[11px] text-slate-500 mt-1">Press Enter or comma to add a skill tag.</p>
                </div>
              </div>
            </fieldset>
          </div>
        </Modal>
      )}
    </div>
  )
}
