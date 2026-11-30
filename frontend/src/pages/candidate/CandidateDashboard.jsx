import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  FileText,
  Clock,
  Eye,
  CheckCircle,
  XCircle,
  Briefcase,
  Sparkles,
  ArrowRight,
  MapPin,
  Building2,
  Upload,
  Check,
} from 'lucide-react'
import { getDashboard } from '../../api/dashboard'
import StatCard from '../../components/common/StatCard'
import Loading from '../../components/common/Loading'
import ErrorMessage from '../../components/common/ErrorMessage'
import StatusBadge from '../../components/common/StatusBadge'
import {
  PieChart,
  Pie,
  Cell,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from 'recharts'

const PIE_COLORS = ['#f59e0b', '#3b82f6', '#10b981', '#94a3b8']

export default function CandidateDashboard() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const load = async () => {
    setLoading(true)
    setError('')
    try {
      const res = await getDashboard()
      setData(res.data)
    } catch {
      setError('Failed to load dashboard.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() }, [])

  if (loading) return <Loading />
  if (error) return <ErrorMessage message={error} onRetry={load} />

  const stats = data?.statistics || {}
  const profile = data?.profile || {}
  const recentApps = data?.recent_applications || []
  const recommendedJobs = data?.recommended_jobs || []
  const completionRate = profile.completion_rate || 75

  const chartData = [
    { name: 'Pending Review', value: stats.pending || 0 },
    { name: 'Under Review', value: stats.reviewing || 0 },
    { name: 'Accepted', value: stats.accepted || 0 },
    { name: 'Declined', value: stats.rejected || 0 },
  ].filter(d => d.value > 0)

  return (
    <div className="space-y-6 max-w-7xl">
      {/* Hero Welcome & Profile Status Banner */}
      <div className="relative overflow-hidden rounded-2xl bg-gradient-to-r from-slate-900 via-indigo-950 to-slate-900 text-white p-6 sm:p-8 shadow-sm">
        <div className="relative z-10 flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div className="space-y-2">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-semibold bg-indigo-500/20 text-indigo-300 border border-indigo-500/30">
              <Sparkles className="w-3.5 h-3.5" />
              Candidate Career Hub
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight">
              Welcome back{profile.full_name ? `, ${profile.full_name}` : ''}!
            </h1>
            <p className="text-slate-300 text-sm max-w-xl leading-relaxed">
              Track the progress of your job applications, discover relevant openings matching your skills, and manage your CV.
            </p>
          </div>

          {/* Profile completion gauge */}
          <div className="bg-white/10 backdrop-blur-md border border-white/15 rounded-xl p-4 min-w-[220px] space-y-2">
            <div className="flex items-center justify-between text-xs font-semibold">
              <span className="text-slate-200">Profile Strength</span>
              <span className="text-indigo-300 font-bold">{completionRate}%</span>
            </div>
            <div className="w-full bg-white/20 h-2 rounded-full overflow-hidden">
              <div
                className="bg-gradient-to-r from-indigo-400 to-emerald-400 h-full rounded-full transition-all duration-500"
                style={{ width: `${completionRate}%` }}
              />
            </div>
            <div className="flex items-center justify-between pt-1">
              <span className="text-[11px] text-slate-300 flex items-center gap-1">
                {profile.cv_filename ? <Check className="w-3 h-3 text-emerald-400" /> : <Upload className="w-3 h-3 text-amber-400" />}
                {profile.cv_filename ? 'CV Uploaded' : 'No CV uploaded'}
              </span>
              <Link
                to="/candidate/profile"
                className="text-[11px] font-semibold text-indigo-300 hover:text-white underline underline-offset-2"
              >
                Edit
              </Link>
            </div>
          </div>
        </div>

        {/* Decorative background glow */}
        <div className="absolute -right-12 -top-12 w-64 h-64 rounded-full bg-indigo-500/10 blur-3xl pointer-events-none" />
      </div>

      {/* KPI Stats Grid */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard
          icon={FileText}
          label="Total Applications"
          value={stats.total_applications}
          sub="Submitted so far"
          color="indigo"
        />
        <StatCard
          icon={Clock}
          label="Pending Review"
          value={stats.pending}
          sub="Awaiting recruiter check"
          color="amber"
        />
        <StatCard
          icon={Eye}
          label="Under Review"
          value={stats.reviewing}
          sub="Currently being vetted"
          color="blue"
        />
        <StatCard
          icon={CheckCircle}
          label="Accepted"
          value={stats.accepted}
          sub="Positive feedback / offer"
          color="green"
        />
      </div>

      {/* Two Column Layout: Recent Applications & Recommended Jobs */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Recent Applications Feed */}
        <div className="card p-5 lg:col-span-2 space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div>
              <h2 className="text-base font-bold text-slate-800">My Recent Applications</h2>
              <p className="text-xs text-slate-400 mt-0.5">Real-time status updates from recruiters</p>
            </div>
            <Link
              to="/candidate/applications"
              className="text-xs text-indigo-600 hover:text-indigo-800 font-semibold flex items-center gap-1"
            >
              View all <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>

          {recentApps.length > 0 ? (
            <div className="divide-y divide-slate-100">
              {recentApps.map((app) => (
                <div key={app.id} className="py-3 flex items-center justify-between gap-3 hover:bg-slate-50/50 rounded-lg px-2 -mx-2 transition-colors">
                  <div className="min-w-0">
                    <p className="text-sm font-semibold text-slate-800 truncate">
                      {app.job_title}
                    </p>
                    <div className="flex items-center gap-3 text-xs text-slate-400 mt-1">
                      <span className="flex items-center gap-1 text-slate-600 font-medium">
                        <Building2 className="w-3.5 h-3.5 text-slate-400" />
                        {app.company_name}
                      </span>
                      <span>•</span>
                      <span className="flex items-center gap-1">
                        <MapPin className="w-3.5 h-3.5 text-slate-400" />
                        {app.location}
                      </span>
                      <span>•</span>
                      <span>{app.applied_at ? new Date(app.applied_at).toLocaleDateString() : ''}</span>
                    </div>
                  </div>

                  <div className="flex-shrink-0">
                    <StatusBadge status={app.status} />
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="text-center py-8 text-slate-400 space-y-2">
              <FileText className="w-8 h-8 mx-auto opacity-40" />
              <p className="text-sm">You haven't submitted any applications yet.</p>
              <Link to="/candidate/jobs" className="btn-primary text-xs inline-flex">
                Browse Open Jobs
              </Link>
            </div>
          )}
        </div>

        {/* Application Status Chart */}
        <div className="card p-5 space-y-4 flex flex-col">
          <div>
            <h2 className="text-base font-bold text-slate-800">Status Breakdown</h2>
            <p className="text-xs text-slate-400 mt-0.5">Application progress overview</p>
          </div>

          <div className="flex-1 min-h-[220px]">
            {chartData.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={chartData}
                    cx="50%"
                    cy="50%"
                    innerRadius={50}
                    outerRadius={75}
                    paddingAngle={4}
                    dataKey="value"
                  >
                    {chartData.map((_, index) => (
                      <Cell key={`cell-${index}`} fill={PIE_COLORS[index % PIE_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{ backgroundColor: '#1e293b', borderRadius: '8px', color: '#fff', border: 'none', fontSize: '12px' }}
                  />
                  <Legend
                    verticalAlign="bottom"
                    iconType="circle"
                    formatter={(val) => <span className="text-xs text-slate-600 font-medium">{val}</span>}
                  />
                </PieChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full flex items-center justify-center text-xs text-slate-400">
                Submit applications to see your progress chart.
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Recommended Jobs Section */}
      {recommendedJobs.length > 0 && (
        <div className="card p-5 space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div className="flex items-center gap-2">
              <Sparkles className="w-5 h-5 text-indigo-600" />
              <div>
                <h2 className="text-base font-bold text-slate-800">Recommended For Your Skills</h2>
                <p className="text-xs text-slate-400 mt-0.5">Curated job openings based on your profile skills</p>
              </div>
            </div>
            <Link
              to="/candidate/jobs"
              className="text-xs text-indigo-600 hover:text-indigo-800 font-semibold flex items-center gap-1"
            >
              Browse all jobs <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {recommendedJobs.map((job) => (
              <div
                key={job.id}
                className="border border-slate-200 hover:border-indigo-200 hover:shadow-xs rounded-xl p-4 transition-all flex flex-col justify-between space-y-3"
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <h3 className="text-sm font-bold text-slate-800">{job.title}</h3>
                    <span className="text-[11px] font-semibold text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded-full flex-shrink-0">
                      {job.matched_skills_count} skill{job.matched_skills_count === 1 ? '' : 's'} matched
                    </span>
                  </div>
                  <div className="flex items-center gap-2 text-xs text-slate-500 mt-1">
                    <MapPin className="w-3.5 h-3.5 text-slate-400" />
                    <span>{job.location || 'Remote'}</span>
                    {job.min_experience > 0 && (
                      <>
                        <span>•</span>
                        <span>{job.min_experience} yrs min exp</span>
                      </>
                    )}
                  </div>
                  {job.required_skills?.length > 0 && (
                    <div className="flex flex-wrap gap-1 mt-2.5">
                      {job.required_skills.slice(0, 4).map((s) => (
                        <span key={s} className="px-2 py-0.5 rounded bg-slate-100 text-slate-600 text-[11px]">
                          {s}
                        </span>
                      ))}
                    </div>
                  )}
                </div>

                <div className="pt-2 border-t border-slate-100 flex items-center justify-end">
                  <Link
                    to="/candidate/jobs"
                    className="btn-primary text-xs py-1.5 px-3"
                  >
                    View & Apply
                  </Link>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
