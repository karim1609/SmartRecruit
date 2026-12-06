import { useEffect, useState } from 'react'
import { getMyJobOffers } from '../../api/jobOffers'
import { matchCandidates, getMatchingHealth } from '../../api/matching'
import { downloadCandidateCVById } from '../../api/candidates'
import Loading from '../../components/common/Loading'
import toast from 'react-hot-toast'
import {
  BrainCircuit,
  AlertCircle,
  Zap,
  Mail,
  Phone,
  MapPin,
  Briefcase,
  CheckCircle2,
  XCircle,
  FileText,
  Download,
  Sparkles,
  RefreshCw,
  ChevronDown,
  ChevronUp,
  GraduationCap,
} from 'lucide-react'

export default function Matching() {
  const [jobs, setJobs] = useState([])
  const [selectedJob, setSelectedJob] = useState('')
  const [topK, setTopK] = useState(5)
  const [results, setResults] = useState(null)
  const [loading, setLoading] = useState(false)
  const [jobsLoading, setJobsLoading] = useState(true)
  const [serviceStatus, setServiceStatus] = useState(null)
  const [error, setError] = useState('')
  const [downloadingId, setDownloadingId] = useState(null)
  const [expandedId, setExpandedId] = useState(null)

  useEffect(() => {
    const init = async () => {
      setJobsLoading(true)
      try {
        const [jobsRes, healthRes] = await Promise.allSettled([
          getMyJobOffers(),
          getMatchingHealth()
        ])
        if (jobsRes.status === 'fulfilled') setJobs(jobsRes.value.data)
        if (healthRes.status === 'fulfilled') setServiceStatus(healthRes.value.data)
      } catch {}
      setJobsLoading(false)
    }
    init()
  }, [])

  const handleMatch = async (forceRefresh = false) => {
    if (!selectedJob) {
      toast.error('Please select a job offer first.')
      return
    }
    setLoading(true)
    setError('')
    try {
      const res = await matchCandidates(selectedJob, topK, forceRefresh)
      setResults(res.data)
      if (forceRefresh) {
        toast.success('Matching cache refreshed with latest data.')
      }
    } catch (err) {
      const msg = err.response?.data?.detail || 'AI matching service is unavailable.'
      setError(msg)
    } finally {
      setLoading(false)
    }
  }

  const handleDownloadCV = async (candidate) => {
    const candidateId = candidate.candidate_id || candidate.id
    if (!candidateId) return
    setDownloadingId(candidateId)
    try {
      const res = await downloadCandidateCVById(candidateId)
      const filename = candidate.cv_filename || `${candidate.candidate_name || candidate.full_name || 'candidate'}_CV.pdf`
      const url = window.URL.createObjectURL(new Blob([res.data]))
      const link = document.createElement('a')
      link.href = url
      link.setAttribute('download', filename)
      document.body.appendChild(link)
      link.click()
      link.parentNode.removeChild(link)
      window.URL.revokeObjectURL(url)
      toast.success('CV downloaded successfully.')
    } catch {
      toast.error('Failed to download CV file.')
    } finally {
      setDownloadingId(null)
    }
  }

  const getScoreBadge = (scoreVal) => {
    const pct = Math.round((scoreVal || 0) * 100)
    if (pct >= 75) {
      return {
        bg: 'bg-emerald-50 text-emerald-700 border-emerald-200',
        bar: 'bg-emerald-500',
        label: 'Strong Match',
        pct,
      }
    }
    if (pct >= 50) {
      return {
        bg: 'bg-indigo-50 text-indigo-700 border-indigo-200',
        bar: 'bg-indigo-500',
        label: 'Good Match',
        pct,
      }
    }
    return {
      bg: 'bg-amber-50 text-amber-700 border-amber-200',
      bar: 'bg-amber-500',
      label: 'Partial Match',
      pct,
    }
  }

  const getInitials = (name) => {
    if (!name) return 'CD'
    const parts = name.trim().split(/\s+/)
    if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase()
    return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase()
  }

  if (jobsLoading) return <Loading />

  return (
    <div className="max-w-4xl space-y-6">
      {/* Header */}
      <div>
        <div className="flex items-center gap-3 mb-2">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-indigo-600 to-violet-500 flex items-center justify-center text-white shadow-sm">
            <BrainCircuit className="w-5 h-5" />
          </div>
          <div>
            <h1 className="text-2xl font-bold text-slate-800">AI Candidate Matching</h1>
            <p className="text-slate-500 text-sm">
              Semantic AI vector ranking powered by Sentence Transformers & Qdrant.
            </p>
          </div>
        </div>
      </div>

      {/* Engine Status Banner */}
      <div className="bg-slate-50 border border-slate-200 rounded-xl p-3.5 flex flex-wrap items-center justify-between gap-3 text-xs">
        <div className="flex items-center gap-2">
          <span className="flex h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
          <span className="font-semibold text-slate-700">AI Engine Ready</span>
          <span className="text-slate-400">•</span>
          <span className="text-slate-500">Vector Store: <strong className="text-slate-700 font-medium">{serviceStatus?.vector_db === 'connected' ? 'Qdrant (Cosine 384-d)' : 'Active'}</strong></span>
          <span className="text-slate-400">•</span>
          <span className="text-slate-500">Cache: <strong className="text-slate-700 font-medium">{serviceStatus?.cache === 'connected' ? 'Redis' : 'Active'}</strong></span>
        </div>
        <div className="text-slate-400">
          Embedding Model: <span className="font-mono text-indigo-600">all-MiniLM-L6-v2</span>
        </div>
      </div>

      {/* Controls Card */}
      <div className="card p-6 space-y-5">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          <div className="md:col-span-3">
            <label className="block text-sm font-semibold text-slate-700 mb-1.5">Select Job Offer</label>
            <select
              className="input-field"
              value={selectedJob}
              onChange={e => setSelectedJob(e.target.value)}
            >
              <option value="">— Choose a job offer —</option>
              {jobs.map(j => (
                <option key={j.id} value={j.id}>{j.title} ({j.status})</option>
              ))}
            </select>
            {jobs.length === 0 && (
              <p className="text-xs text-slate-400 mt-1">No job offers found. Create one first.</p>
            )}
          </div>

          <div>
            <label className="block text-sm font-semibold text-slate-700 mb-1.5">Top Candidates</label>
            <input
              type="number"
              min={1}
              max={20}
              className="input-field"
              value={topK}
              onChange={e => setTopK(parseInt(e.target.value) || 5)}
            />
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3 pt-2">
          <button
            onClick={() => handleMatch(false)}
            disabled={loading || !selectedJob}
            className="btn-primary flex items-center gap-2"
          >
            <Zap className="w-4 h-4" />
            {loading ? 'Analyzing Candidates...' : 'Find Matching Candidates'}
          </button>

          {results && (
            <button
              onClick={() => handleMatch(true)}
              disabled={loading || !selectedJob}
              className="btn-secondary flex items-center gap-2 text-xs"
              title="Bypass Redis cache and run fresh AI calculation"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
              Recalculate (Bypass Cache)
            </button>
          )}
        </div>
      </div>

      {loading && <Loading text="Generating embeddings and matching candidate profiles..." />}

      {error && (
        <div className="bg-red-50 border border-red-200 rounded-xl p-4 flex items-start gap-3">
          <AlertCircle className="w-5 h-5 text-red-500 flex-shrink-0 mt-0.5" />
          <div>
            <p className="text-sm font-semibold text-red-700">Matching Error</p>
            <p className="text-xs text-red-600 mt-0.5">{error}</p>
          </div>
        </div>
      )}

      {/* Results Section */}
      {results && !error && (
        <div className="space-y-4">
          <div className="flex items-center justify-between border-b border-slate-200 pb-3">
            <div>
              <h2 className="text-base font-bold text-slate-800">
                Matches for <span className="text-indigo-600">{results.job_title}</span>
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Found {results.total_matches} candidate{results.total_matches > 1 ? 's' : ''} ranked by composite compatibility
              </p>
            </div>
            <div className="flex items-center gap-2">
              {results.scoring_mode === 'composite_4' && (
                <span className="text-xs font-semibold px-2.5 py-1 bg-violet-50 text-violet-700 border border-violet-200 rounded-full">
                  Hybrid + Skill Graph
                </span>
              )}
              <span className="text-xs font-semibold px-2.5 py-1 bg-indigo-50 text-indigo-700 border border-indigo-200 rounded-full">
                Top {results.matches?.length || 0} displayed
              </span>
            </div>
          </div>

          {results.matches?.length > 0 ? (
            <div className="space-y-4">
              {results.matches.map((match, i) => {
                const scoreInfo = getScoreBadge(match.overall_score ?? match.score)
                const name = match.candidate_name || match.full_name || `Candidate ${i + 1}`
                const email = match.candidate_email || match.email
                const isExpanded = expandedId === (match.candidate_id || i)
                const candidateId = match.candidate_id || i

                return (
                  <div
                    key={candidateId}
                    className="card p-5 hover:border-slate-300 transition-all shadow-sm space-y-4"
                  >
                    {/* Top Row: Candidate Identity & Score */}
                    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                      <div className="flex items-center gap-3">
                        <div className="w-11 h-11 rounded-full bg-gradient-to-tr from-indigo-500 to-indigo-700 text-white font-bold text-sm flex items-center justify-center shadow-inner flex-shrink-0">
                          {getInitials(name)}
                        </div>
                        <div>
                          <div className="flex items-center gap-2">
                            <h3 className="font-bold text-slate-800 text-base">{name}</h3>
                            <span className="text-[11px] font-semibold text-slate-400 bg-slate-100 px-2 py-0.5 rounded">
                              #{i + 1} Match
                            </span>
                          </div>
                          {/* Contact information badges */}
                          <div className="flex flex-wrap items-center gap-3 text-xs text-slate-500 mt-1">
                            {email && (
                              <a
                                href={`mailto:${email}?subject=Regarding your profile for ${results.job_title}`}
                                className="flex items-center gap-1 text-slate-600 hover:text-indigo-600 hover:underline"
                              >
                                <Mail className="w-3.5 h-3.5 text-slate-400" />
                                {email}
                              </a>
                            )}
                            {match.phone && (
                              <span className="flex items-center gap-1">
                                <Phone className="w-3.5 h-3.5 text-slate-400" />
                                {match.phone}
                              </span>
                            )}
                            {match.location && (
                              <span className="flex items-center gap-1">
                                <MapPin className="w-3.5 h-3.5 text-slate-400" />
                                {match.location}
                              </span>
                            )}
                            {match.years_of_experience !== undefined && (
                              <span className="flex items-center gap-1">
                                <Briefcase className="w-3.5 h-3.5 text-slate-400" />
                                {match.years_of_experience > 0 ? `${match.years_of_experience} yrs exp` : 'Entry Level'}
                              </span>
                            )}
                          </div>
                        </div>
                      </div>

                      {/* Overall Score Badge */}
                      <div className={`flex items-center gap-2 px-3 py-1.5 rounded-xl border ${scoreInfo.bg} self-start sm:self-auto`}>
                        <div className="text-right">
                          <div className="text-xs font-semibold leading-tight">{scoreInfo.label}</div>
                          <div className="text-[11px] opacity-75">Score: {scoreInfo.pct}%</div>
                        </div>
                        <div className="text-lg font-black">{scoreInfo.pct}%</div>
                      </div>
                    </div>

                    {/* Score Breakdown Bar */}
                    <div
                      className={`grid ${
                        match.graph_score !== null && match.graph_score !== undefined
                          ? 'grid-cols-2 sm:grid-cols-4'
                          : 'grid-cols-3'
                      } gap-2 bg-slate-50 rounded-lg p-2.5 text-center text-xs`}
                    >
                      <div>
                        <div className="text-[11px] text-slate-400 font-medium">Semantic Sim.</div>
                        <div className="font-bold text-slate-700">
                          {Math.round(((match.semantic_similarity ?? match.score ?? 0) * 100))}%
                        </div>
                      </div>
                      <div>
                        <div className="text-[11px] text-slate-400 font-medium">Skills Overlap</div>
                        <div className="font-bold text-slate-700">
                          {Math.round(((match.skills_compatibility ?? 0) * 100))}%
                        </div>
                      </div>
                      <div>
                        <div className="text-[11px] text-slate-400 font-medium">Experience Fit</div>
                        <div className="font-bold text-slate-700">
                          {Math.round(((match.experience_relevance ?? 1.0) * 100))}%
                        </div>
                      </div>
                      {match.graph_score !== null && match.graph_score !== undefined && (
                        <div>
                          <div className="text-[11px] text-violet-500 font-medium">Skill Graph</div>
                          <div className="font-bold text-violet-700">
                            {Math.round(match.graph_score * 100)}%
                          </div>
                        </div>
                      )}
                    </div>

                    {/* AI Explanation Note */}
                    {match.explanation && (
                      <div className="bg-indigo-50/70 border border-indigo-100 rounded-lg p-3 flex items-start gap-2.5 text-xs text-indigo-900">
                        <Sparkles className="w-4 h-4 text-indigo-600 flex-shrink-0 mt-0.5" />
                        <div className="leading-relaxed">
                          <strong className="font-semibold text-indigo-950">AI Evaluation: </strong>
                          {match.explanation}
                        </div>
                      </div>
                    )}

                    {/* Skills Matrix */}
                    <div className="space-y-2">
                      {/* Matched Required Skills */}
                      {match.matched_skills?.length > 0 && (
                        <div>
                          <div className="text-[11px] font-semibold text-slate-500 mb-1 flex items-center gap-1">
                            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                            Matched Job Requirements:
                          </div>
                          <div className="flex flex-wrap gap-1.5">
                            {match.matched_skills.map(skill => (
                              <span
                                key={skill}
                                className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 text-xs font-medium"
                              >
                                ✓ {skill}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* Related Skills via Ontology */}
                      {match.related_skills?.length > 0 && (
                        <div>
                          <div className="text-[11px] font-semibold text-slate-500 mb-1 flex items-center gap-1">
                            <Sparkles className="w-3.5 h-3.5 text-violet-600" />
                            Related Skills (via Skill Graph):
                          </div>
                          <div className="flex flex-wrap gap-1.5">
                            {match.related_skills.map((rel, idx) => (
                              <span
                                key={`${rel.required}-${rel.via}-${idx}`}
                                className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-violet-50 text-violet-700 border border-violet-200 text-xs font-medium"
                              >
                                {rel.required} <span className="text-violet-400">via</span> {rel.via}
                                {rel.depth ? ` (d${rel.depth})` : ''}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* Missing Required Skills */}
                      {match.missing_skills?.length > 0 && (
                        <div>
                          <div className="text-[11px] font-semibold text-slate-500 mb-1 flex items-center gap-1">
                            <XCircle className="w-3.5 h-3.5 text-amber-500" />
                            Missing Job Skills:
                          </div>
                          <div className="flex flex-wrap gap-1.5">
                            {match.missing_skills.map(skill => (
                              <span
                                key={skill}
                                className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-amber-50 text-amber-700 border border-amber-200 text-xs font-medium"
                              >
                                ✕ {skill}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* Other candidate skills */}
                      {match.candidate_skills?.length > 0 && (
                        <div>
                          <div className="text-[11px] font-semibold text-slate-400 mb-1">
                            Other Candidate Skills:
                          </div>
                          <div className="flex flex-wrap gap-1">
                            {match.candidate_skills.slice(0, 10).map(skill => (
                              <span
                                key={skill}
                                className="px-2 py-0.5 rounded bg-slate-100 text-slate-600 text-xs"
                              >
                                {skill}
                              </span>
                            ))}
                            {match.candidate_skills.length > 10 && (
                              <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-400 text-xs">
                                +{match.candidate_skills.length - 10} more
                              </span>
                            )}
                          </div>
                        </div>
                      )}
                    </div>

                    {/* Expandable details: Experience & Education */}
                    {isExpanded && (
                      <div className="border-t border-slate-100 pt-3 space-y-3 text-xs">
                        {match.experience?.length > 0 && (
                          <div>
                            <div className="font-semibold text-slate-700 flex items-center gap-1.5 mb-1.5">
                              <Briefcase className="w-3.5 h-3.5 text-indigo-600" />
                              Past Experience
                            </div>
                            <div className="space-y-1.5 pl-2">
                              {match.experience.map((exp, expIdx) => (
                                <div key={expIdx} className="border-l-2 border-indigo-200 pl-2">
                                  <div className="font-semibold text-slate-800">
                                    {exp.position} {exp.company && <span className="font-normal text-slate-500">at {exp.company}</span>}
                                    {exp.years && <span className="text-[11px] text-slate-400 ml-2 font-normal">({exp.years} yrs)</span>}
                                  </div>
                                  {exp.description && (
                                    <div className="text-slate-500 text-[11px] line-clamp-2 mt-0.5">{exp.description}</div>
                                  )}
                                </div>
                              ))}
                            </div>
                          </div>
                        )}

                        {match.education?.length > 0 && (
                          <div>
                            <div className="font-semibold text-slate-700 flex items-center gap-1.5 mb-1.5">
                              <GraduationCap className="w-3.5 h-3.5 text-indigo-600" />
                              Education
                            </div>
                            <div className="space-y-1 pl-2">
                              {match.education.map((edu, eduIdx) => (
                                <div key={eduIdx} className="text-slate-600">
                                  <span className="font-medium text-slate-800">{edu.degree || 'Degree'}</span>
                                  {edu.institution && ` — ${edu.institution}`}
                                  {edu.graduation_year && <span className="text-slate-400 ml-1">({edu.graduation_year})</span>}
                                </div>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>
                    )}

                    {/* Bottom Action Footer */}
                    <div className="border-t border-slate-100 pt-3 flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        {match.cv_filename ? (
                          <button
                            onClick={() => handleDownloadCV(match)}
                            disabled={downloadingId === candidateId}
                            className="btn-secondary flex items-center gap-1.5 text-xs py-1.5 px-3"
                          >
                            <Download className="w-3.5 h-3.5" />
                            {downloadingId === candidateId ? 'Downloading...' : `Download CV (${match.cv_filename.slice(0, 18)}...)`}
                          </button>
                        ) : (
                          <span className="text-xs text-slate-400 italic">No CV document attached</span>
                        )}

                        {email && (
                          <a
                            href={`mailto:${email}?subject=SmartRecruit: Opportunity for ${results.job_title}`}
                            className="btn-secondary flex items-center gap-1.5 text-xs py-1.5 px-3"
                          >
                            <Mail className="w-3.5 h-3.5" />
                            Contact
                          </a>
                        )}
                      </div>

                      {(match.experience?.length > 0 || match.education?.length > 0) && (
                        <button
                          onClick={() => setExpandedId(isExpanded ? null : candidateId)}
                          className="text-xs text-indigo-600 hover:text-indigo-800 font-medium flex items-center gap-1"
                        >
                          {isExpanded ? (
                            <>Hide Profile Details <ChevronUp className="w-3.5 h-3.5" /></>
                          ) : (
                            <>View Full Background <ChevronDown className="w-3.5 h-3.5" /></>
                          )}
                        </button>
                      )}
                    </div>
                  </div>
                )
              })}
            </div>
          ) : (
            <div className="card text-center py-12 text-slate-400">
              <FileText className="w-10 h-10 mx-auto mb-3 opacity-40" />
              <p className="font-medium text-slate-600">No matching candidates found.</p>
              <p className="text-xs text-slate-400 mt-1">Try increasing Top K or loosening required job skills.</p>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
