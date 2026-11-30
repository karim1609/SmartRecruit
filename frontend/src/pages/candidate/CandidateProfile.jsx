import { useEffect, useState, useRef } from 'react'
import {
  getCandidateProfile,
  updateCandidateProfile,
  uploadCandidateCV,
  downloadCandidateCV,
  deleteCandidateCV,
  extractSkillsFromCV,
} from '../../api/candidates'
import Loading from '../../components/common/Loading'
import ErrorMessage from '../../components/common/ErrorMessage'
import toast from 'react-hot-toast'
import {
  Plus, X, Save, FileText, Upload, Download, Trash2, CheckCircle2,
  User, GraduationCap, Briefcase, Sparkles, Info
} from 'lucide-react'
import { downloadBlob } from '../../utils/download'

const emptyEducation = { degree: '', institution: '', field_of_study: '', graduation_year: '' }
const emptyExperience = { position: '', company: '', description: '', years: 0 }

export default function CandidateProfile() {
  const [profile, setProfile] = useState(null)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [uploadingCV, setUploadingCV] = useState(false)
  const [downloadingCV, setDownloadingCV] = useState(false)
  const [extractingSkills, setExtractingSkills] = useState(false)
  const [selectedCVFile, setSelectedCVFile] = useState(null)
  const fileInputRef = useRef(null)
  const [error, setError] = useState('')
  const [form, setForm] = useState({
    full_name: '',
    phone: '',
    location: '',
    skills: [],
    education: [],
    experience: [],
  })
  const [newSkill, setNewSkill] = useState('')

  const load = async () => {
    setLoading(true)
    try {
      const res = await getCandidateProfile()
      setProfile(res.data)
      setForm({
        full_name: res.data.full_name || '',
        phone: res.data.phone || '',
        location: res.data.location || '',
        skills: res.data.skills || [],
        education: (res.data.education || []).map(e => ({
          degree: e.degree || '',
          institution: e.institution || '',
          field_of_study: e.field_of_study || '',
          graduation_year: e.graduation_year ?? '',
        })),
        experience: (res.data.experience || []).map(x => ({
          position: x.position || '',
          company: x.company || '',
          description: x.description || '',
          years: x.years ?? 0,
        })),
      })
    } catch {
      setError('Failed to load profile.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() }, [])

  /* ---------- Skills ---------- */
  const addSkill = () => {
    const s = newSkill.trim()
    if (s && !form.skills.includes(s)) {
      setForm({ ...form, skills: [...form.skills, s] })
      setNewSkill('')
    }
  }
  const removeSkill = (s) => setForm({ ...form, skills: form.skills.filter(sk => sk !== s) })

  /* ---------- Education ---------- */
  const addEducation = () => setForm({ ...form, education: [...form.education, { ...emptyEducation }] })
  const removeEducation = (i) => setForm({ ...form, education: form.education.filter((_, idx) => idx !== i) })
  const updateEducation = (i, key, value) =>
    setForm({ ...form, education: form.education.map((e, idx) => idx === i ? { ...e, [key]: value } : e) })

  /* ---------- Experience ---------- */
  const addExperience = () => setForm({ ...form, experience: [...form.experience, { ...emptyExperience }] })
  const removeExperience = (i) => setForm({ ...form, experience: form.experience.filter((_, idx) => idx !== i) })
  const updateExperience = (i, key, value) =>
    setForm({ ...form, experience: form.experience.map((x, idx) => idx === i ? { ...x, [key]: value } : x) })

  const handleSubmit = async (e) => {
    e.preventDefault()
    setSaving(true)
    try {
      const payload = {}
      if (form.full_name) payload.full_name = form.full_name
      payload.phone = form.phone || null
      payload.location = form.location || null
      payload.skills = form.skills

      // Only send well-formed entries (backend requires degree+institution / position+company)
      payload.education = form.education
        .filter(ed => ed.degree.trim() && ed.institution.trim())
        .map(ed => {
          const entry = {
            degree: ed.degree.trim(),
            institution: ed.institution.trim(),
          }
          if (ed.field_of_study.trim()) entry.field_of_study = ed.field_of_study.trim()
          if (ed.graduation_year !== '' && ed.graduation_year !== null && !Number.isNaN(Number(ed.graduation_year))) {
            entry.graduation_year = parseInt(ed.graduation_year)
          }
          return entry
        })

      payload.experience = form.experience
        .filter(x => x.position.trim() && x.company.trim())
        .map(x => {
          const entry = {
            position: x.position.trim(),
            company: x.company.trim(),
            years: parseFloat(x.years) || 0,
          }
          if (x.description.trim()) entry.description = x.description.trim()
          return entry
        })

      await updateCandidateProfile(payload)
      toast.success('Profile updated!')
      load()
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Update failed.')
    } finally {
      setSaving(false)
    }
  }

  /* ---------- CV ---------- */
  const handleCVUpload = async () => {
    if (!selectedCVFile) { toast.error('Please select a file first.'); return }
    setUploadingCV(true)
    try {
      const res = await uploadCandidateCV(selectedCVFile)
      const count = res.data?.parsed_skills?.length || 0
      toast.success(
        count > 0
          ? `CV uploaded! Auto-extracted and saved ${count} skills to your profile.`
          : (res.data?.message || 'CV uploaded successfully!')
      )
      setSelectedCVFile(null)
      if (fileInputRef.current) fileInputRef.current.value = ''
      await load()
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to upload CV.')
    } finally {
      setUploadingCV(false)
    }
  }

  const handleExtractSkills = async () => {
    setExtractingSkills(true)
    try {
      const res = await extractSkillsFromCV()
      toast.success(res.data?.message || 'Skills extracted and saved to your profile!')
      await load()
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to extract skills from CV.')
    } finally {
      setExtractingSkills(false)
    }
  }

  const handleCVDownload = async () => {
    setDownloadingCV(true)
    try {
      const res = await downloadCandidateCV()
      downloadBlob(res.data, profile?.cv_filename || 'my_cv.pdf')
      toast.success('CV downloaded.')
    } catch {
      toast.error('Failed to download CV.')
    } finally {
      setDownloadingCV(false)
    }
  }

  const handleCVDelete = async () => {
    if (!confirm('Are you sure you want to delete your current CV?')) return
    try {
      await deleteCandidateCV()
      toast.success('CV removed and skills reset.')
      setForm(prev => ({ ...prev, skills: [] }))
      await load()
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to delete CV.')
    }
  }

  if (loading) return <Loading />
  if (error) return <ErrorMessage message={error} onRetry={load} />

  return (
    <div className="max-w-4xl space-y-6">
      {/* Page header */}
      <div>
        <h1 className="page-title">My Profile</h1>
        <p className="page-subtitle">Update your professional information, skills, background, and curriculum vitae (CV).</p>
      </div>

      {/* ---------- CV Upload & Management ---------- */}
      <section className="card p-5 sm:p-6">
        <div className="flex items-center justify-between gap-3 mb-4">
          <div className="flex items-center gap-3">
            <div className="p-2 bg-indigo-50 text-indigo-600 rounded-lg shrink-0">
              <FileText className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-[15px] font-semibold text-slate-900">Curriculum Vitae (CV)</h2>
              <p className="text-xs text-slate-500 mt-0.5">Stored in your profile and used for 1-click job applications</p>
            </div>
          </div>
          {profile?.cv_filename && (
            <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200 shrink-0">
              <CheckCircle2 className="w-3.5 h-3.5" />
              CV Available
            </span>
          )}
        </div>

        {profile?.cv_filename ? (
          <div className="bg-slate-50 border border-slate-200 rounded-lg p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-4">
            <div className="flex items-center gap-3 overflow-hidden min-w-0">
              <div className="p-2.5 bg-white border border-slate-200 rounded-lg shadow-sm text-indigo-600 shrink-0">
                <FileText className="w-5 h-5" />
              </div>
              <div className="min-w-0">
                <p className="text-sm font-semibold text-slate-800 truncate" title={profile.cv_filename}>
                  {profile.cv_filename}
                </p>
                <p className="text-xs text-slate-500">Attached to your candidate profile</p>
              </div>
            </div>
            <div className="flex items-center gap-2 shrink-0">
              <button
                type="button"
                onClick={handleExtractSkills}
                disabled={extractingSkills}
                className="btn-secondary text-xs py-1.5 px-3 flex items-center gap-1.5 text-indigo-700 bg-indigo-50/80 hover:bg-indigo-100 border-indigo-200"
                title="Extract and auto-fill skills from this CV into your profile"
              >
                <Sparkles className="w-3.5 h-3.5 text-indigo-600" />
                {extractingSkills ? 'Extracting...' : 'Extract Skills'}
              </button>
              <button type="button" onClick={handleCVDownload} disabled={downloadingCV} className="btn-secondary text-xs py-1.5 px-3">
                <Download className="w-3.5 h-3.5 text-slate-600" />
                {downloadingCV ? 'Downloading...' : 'Download'}
              </button>
              <button type="button" onClick={handleCVDelete} className="icon-btn hover:text-rose-600 hover:bg-rose-50" title="Delete CV" aria-label="Delete CV">
                <Trash2 className="w-4 h-4" />
              </button>
            </div>
          </div>
        ) : (
          <div className="border border-dashed border-slate-300 rounded-lg p-5 text-center mb-4 bg-slate-50/50">
            <FileText className="w-8 h-8 text-slate-400 mx-auto mb-2" />
            <p className="text-sm font-medium text-slate-700">No CV uploaded yet</p>
            <p className="text-xs text-slate-500 mt-0.5">Upload your CV to apply to jobs quickly without re-uploading each time.</p>
          </div>
        )}

        <div className="pt-4 border-t border-slate-100">
          <label className="section-label block mb-2">
            {profile?.cv_filename ? 'Replace Current CV' : 'Upload New CV'}
          </label>
          <div className="flex flex-col sm:flex-row gap-3">
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,.doc,.docx,.txt"
              onChange={(e) => setSelectedCVFile(e.target.files[0] || null)}
              className="block w-full text-xs text-slate-500 file:mr-3 file:py-2 file:px-4 file:rounded-lg file:border-0 file:text-xs file:font-semibold file:bg-indigo-50 file:text-indigo-700 hover:file:bg-indigo-100 cursor-pointer"
            />
            <button
              type="button"
              onClick={handleCVUpload}
              disabled={!selectedCVFile || uploadingCV}
              className="btn-primary text-xs py-2 px-4 shrink-0"
            >
              <Upload className="w-3.5 h-3.5" />
              {uploadingCV ? 'Uploading...' : 'Save CV'}
            </button>
          </div>
          <p className="text-[11px] text-slate-500 mt-2">Accepted formats: PDF, DOC, DOCX, TXT (Max 10MB)</p>
        </div>
      </section>

      {/* ---------- Main form ---------- */}
      <form onSubmit={handleSubmit} className="space-y-6">
        {/* Personal Info */}
        <section className="card p-5 sm:p-6 space-y-4">
          <div className="flex items-center gap-2">
            <div className="p-1.5 bg-slate-100 rounded-md text-slate-500"><User className="w-4 h-4" /></div>
            <h2 className="text-[15px] font-semibold text-slate-900">Personal Info</h2>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="input-label">Full Name <span className="text-rose-500">*</span></label>
              <input
                className="input-field"
                value={form.full_name}
                onChange={e => setForm({ ...form, full_name: e.target.value })}
                minLength={2}
                required
              />
            </div>
            <div>
              <label className="input-label">Phone</label>
              <input
                className="input-field"
                value={form.phone}
                onChange={e => setForm({ ...form, phone: e.target.value })}
                placeholder="+1234567890"
              />
            </div>
            <div className="sm:col-span-2">
              <label className="input-label">Location</label>
              <input
                className="input-field"
                value={form.location}
                onChange={e => setForm({ ...form, location: e.target.value })}
                placeholder="City, Country"
              />
            </div>
          </div>
        </section>

        {/* Skills chips */}
        <section className="card p-5 sm:p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <div className="p-1.5 bg-slate-100 rounded-md text-slate-500"><Sparkles className="w-4 h-4" /></div>
              <div>
                <h2 className="text-[15px] font-semibold text-slate-900">Skills ({form.skills.length})</h2>
                <p className="text-[11px] text-slate-500">Auto-extracted from your CV or added manually</p>
              </div>
            </div>
            {profile?.cv_filename && (
              <button
                type="button"
                onClick={handleExtractSkills}
                disabled={extractingSkills}
                className="btn-secondary text-xs py-1 px-2.5 flex items-center gap-1.5 text-indigo-700 bg-indigo-50/80 hover:bg-indigo-100 border-indigo-200"
                title="Re-extract skills from your attached CV document"
              >
                <Sparkles className="w-3.5 h-3.5 text-indigo-600" />
                {extractingSkills ? 'Extracting...' : 'Sync from CV'}
              </button>
            )}
          </div>
          <div className="flex flex-wrap gap-1.5">
            {form.skills.length === 0 && <p className="text-xs text-slate-500">No skills added yet.</p>}
            {form.skills.map(sk => (
              <span key={sk} className="chip-brand">
                {sk}
                <button type="button" onClick={() => removeSkill(sk)} className="rounded hover:bg-indigo-100" aria-label={`Remove ${sk}`}>
                  <X className="w-3 h-3" />
                </button>
              </span>
            ))}
          </div>
          <div className="flex gap-2 max-w-md">
            <input
              className="input-field flex-1"
              placeholder="Add a skill..."
              value={newSkill}
              onChange={e => setNewSkill(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && (e.preventDefault(), addSkill())}
            />
            <button type="button" onClick={addSkill} className="btn-secondary px-3" aria-label="Add skill">
              <Plus className="w-4 h-4" />
            </button>
          </div>
        </section>

        {/* Education */}
        <section className="card p-5 sm:p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <div className="p-1.5 bg-slate-100 rounded-md text-slate-500"><GraduationCap className="w-4 h-4" /></div>
              <h2 className="text-[15px] font-semibold text-slate-900">Education</h2>
            </div>
            <button type="button" onClick={addEducation} className="btn-secondary text-xs py-1.5 px-3">
              <Plus className="w-3.5 h-3.5" /> Add
            </button>
          </div>

          {form.education.length === 0 ? (
            <p className="text-xs text-slate-500">No education entries. Add your degrees and institutions.</p>
          ) : (
            <div className="space-y-3">
              {form.education.map((ed, i) => (
                <div key={i} className="rounded-lg border border-slate-200 bg-slate-50/60 p-4 relative">
                  <button
                    type="button"
                    onClick={() => removeEducation(i)}
                    className="absolute top-3 right-3 icon-btn w-7 h-7 hover:text-rose-600 hover:bg-rose-50"
                    title="Remove entry"
                    aria-label="Remove education entry"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pr-8">
                    <div>
                      <label className="input-label">Degree</label>
                      <input className="input-field" value={ed.degree} onChange={e => updateEducation(i, 'degree', e.target.value)} placeholder="e.g. B.Sc. Computer Science" />
                    </div>
                    <div>
                      <label className="input-label">Institution</label>
                      <input className="input-field" value={ed.institution} onChange={e => updateEducation(i, 'institution', e.target.value)} placeholder="University / School" />
                    </div>
                    <div>
                      <label className="input-label">Field of Study</label>
                      <input className="input-field" value={ed.field_of_study} onChange={e => updateEducation(i, 'field_of_study', e.target.value)} placeholder="Optional" />
                    </div>
                    <div>
                      <label className="input-label">Graduation Year</label>
                      <input
                        type="number"
                        className="input-field"
                        value={ed.graduation_year}
                        onChange={e => updateEducation(i, 'graduation_year', e.target.value)}
                        placeholder="e.g. 2022"
                        min={1900}
                        max={2100}
                      />
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>

        {/* Experience */}
        <section className="card p-5 sm:p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <div className="p-1.5 bg-slate-100 rounded-md text-slate-500"><Briefcase className="w-4 h-4" /></div>
              <h2 className="text-[15px] font-semibold text-slate-900">Experience</h2>
            </div>
            <button type="button" onClick={addExperience} className="btn-secondary text-xs py-1.5 px-3">
              <Plus className="w-3.5 h-3.5" /> Add
            </button>
          </div>

          {form.experience.length === 0 ? (
            <p className="text-xs text-slate-500">No experience entries. Add your roles and responsibilities.</p>
          ) : (
            <div className="space-y-3">
              {form.experience.map((x, i) => (
                <div key={i} className="rounded-lg border border-slate-200 bg-slate-50/60 p-4 relative">
                  <button
                    type="button"
                    onClick={() => removeExperience(i)}
                    className="absolute top-3 right-3 icon-btn w-7 h-7 hover:text-rose-600 hover:bg-rose-50"
                    title="Remove entry"
                    aria-label="Remove experience entry"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pr-8">
                    <div>
                      <label className="input-label">Position</label>
                      <input className="input-field" value={x.position} onChange={e => updateExperience(i, 'position', e.target.value)} placeholder="e.g. Frontend Engineer" />
                    </div>
                    <div>
                      <label className="input-label">Company</label>
                      <input className="input-field" value={x.company} onChange={e => updateExperience(i, 'company', e.target.value)} placeholder="Company name" />
                    </div>
                    <div className="sm:col-span-2">
                      <label className="input-label">Description</label>
                      <textarea className="input-field min-h-[70px] resize-y" value={x.description} onChange={e => updateExperience(i, 'description', e.target.value)} placeholder="Key responsibilities and achievements" />
                    </div>
                    <div>
                      <label className="input-label">Years</label>
                      <input
                        type="number"
                        min={0}
                        step={0.5}
                        className="input-field"
                        value={x.years}
                        onChange={e => updateExperience(i, 'years', e.target.value)}
                      />
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>

        {/* Submit */}
        <div className="flex justify-end">
          <button type="submit" disabled={saving} className="btn-primary">
            <Save className="w-4 h-4" />
            {saving ? 'Saving...' : 'Save Profile'}
          </button>
        </div>
      </form>

      {/* Read-only account info */}
      <section className="card p-5">
        <div className="flex items-center gap-2 mb-3">
          <div className="p-1.5 bg-slate-100 rounded-md text-slate-500"><Info className="w-4 h-4" /></div>
          <h2 className="text-sm font-semibold text-slate-700">Account Info</h2>
        </div>
        <div className="text-sm text-slate-600 space-y-1">
          <p>Member since: <span className="font-medium text-slate-800">{profile?.created_at ? new Date(profile.created_at).toLocaleDateString() : '—'}</span></p>
          <p>Profile ID: <span className="font-mono text-xs text-slate-500">{profile?.id}</span></p>
        </div>
      </section>
    </div>
  )
}
