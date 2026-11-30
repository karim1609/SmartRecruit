import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { getDashboard } from '../../api/dashboard'
import StatCard from '../../components/common/StatCard'
import Loading from '../../components/common/Loading'
import ErrorMessage from '../../components/common/ErrorMessage'
import StatusBadge from '../../components/common/StatusBadge'
import {
  Briefcase,
  FileText,
  CheckCircle,
  Clock,
  TrendingUp,
  BrainCircuit,
  Plus,
  Users,
  Sparkles,
  ArrowRight,
  ExternalLink,
  ChevronRight,
  Eye,
} from 'lucide-react'
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
  PieChart,
  Pie,
  Cell,
  Legend,
} from 'recharts'

const STATUS_COLORS = {
  pending: '#f59e0b',
  reviewing: '#3b82f6',
  accepted: '#10b981',
  rejected: '#f43f5e',
}

export default function RecruiterDashboard() {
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
  const recentJobs = data?.recent_jobs || []
  const recentApps = data?.recent_applications || []

  // Funnel & Distribution chart data
  const pipelineData = [
    { name: 'Pending', count: stats.pending_applications || 0, fill: '#f59e0b' },
    { name: 'Under Review', count: stats.reviewing_applications || 0, fill: '#3b82f6' },
    { name: 'Accepted', count: stats.accepted_applications || 0, fill: '#10b981' },
    { name: 'Declined', count: stats.rejected_applications || 0, fill: '#94a3b8' },
  ]

  const pieData = [
    { name: 'Pending', value: stats.pending_applications || 0 },
    { name: 'In Review', value: stats.reviewing_applications || 0 },
    { name: 'Accepted', value: stats.accepted_applications || 0 },
    { name: 'Declined', value: stats.rejected_applications || 0 },
  ].filter(d => d.value > 0)

  const PIE_COLORS = ['#f59e0b', '#3b82f6', '#10b981', '#94a3b8']

  const getInitials = (name) => {
    if (!name) return 'CD'
    const parts = name.trim().split(/\s+/)
    if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase()
    return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase()
  }

  return (
    <div className="space-y-6 max-w-7xl">
      {/* Hero Welcome Banner */}
      <div className="relative overflow-hidden rounded-2xl bg-gradient-to-r from-slate-900 via-indigo-950 to-slate-900 text-white p-6 sm:p-8 shadow-sm">
        <div className="relative z-10 flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div className="space-y-2">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-semibold bg-indigo-500/20 text-indigo-300 border border-indigo-500/30">
              <Sparkles className="w-3.5 h-3.5" />
              SmartRecruit AI Suite
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight">
              Welcome back{profile.full_name ? `, ${profile.full_name}` : ''}!
            </h1>
            <p className="text-slate-300 text-sm max-w-xl leading-relaxed">
              Monitor your talent pipeline, review recent applicants, and find high-compatibility candidates using AI semantic vector matching.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <Link
              to="/recruiter/matching"
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl font-semibold text-sm bg-gradient-to-r from-indigo-500 to-indigo-600 hover:from-indigo-400 hover:to-indigo-500 text-white shadow-md shadow-indigo-500/20 active:scale-95 transition-all"
            >
              <BrainCircuit className="w-4 h-4" />
              AI Matching Engine
            </Link>

            <Link
              to="/recruiter/jobs/create"
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl font-semibold text-sm bg-white/10 hover:bg-white/20 text-white border border-white/20 active:scale-95 transition-all"
            >
              <Plus className="w-4 h-4" />
              Post Job
            </Link>
          </div>
        </div>

        {/* Decorative background glow */}
        <div className="absolute -right-12 -top-12 w-64 h-64 rounded-full bg-indigo-500/10 blur-3xl pointer-events-none" />
      </div>

      {/* KPI Stat Cards Grid */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-4">
        <StatCard
          icon={TrendingUp}
          label="Open Job Offers"
          value={stats.open_jobs}
          sub={`${stats.total_jobs || 0} total jobs`}
          color="green"
        />
        <StatCard
          icon={FileText}
          label="Applications"
          value={stats.total_applications}
          sub="Total submissions"
          color="blue"
        />
        <StatCard
          icon={Users}
          label="Candidate Pool"
          value={stats.total_candidates_pool || stats.indexed_vectors_count}
          sub={`${stats.indexed_vectors_count || 0} AI indexed`}
          color="indigo"
        />
        <StatCard
          icon={Clock}
          label="Needs Review"
          value={stats.pending_applications}
          sub="Pending candidates"
          color="amber"
        />
        <StatCard
          icon={CheckCircle}
          label="Accepted"
          value={stats.accepted_applications}
          sub="Hired or shortlisted"
          color="green"
        />
      </div>

      {/* Analytics Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Pipeline Bar Chart */}
        <div className="card p-5 lg:col-span-2 space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-base font-bold text-slate-800">Recruitment Pipeline Funnel</h2>
              <p className="text-xs text-slate-400 mt-0.5">Distribution of applications across stages</p>
            </div>
            <span className="text-xs font-semibold px-2.5 py-1 bg-slate-100 text-slate-600 rounded-lg">
              Live Data
            </span>
          </div>

          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={pipelineData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
                <XAxis dataKey="name" tick={{ fontSize: 12, fill: '#64748b' }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fontSize: 12, fill: '#64748b' }} axisLine={false} tickLine={false} />
                <Tooltip
                  cursor={{ fill: 'rgba(241, 245, 249, 0.6)' }}
                  contentStyle={{ backgroundColor: '#1e293b', borderRadius: '8px', color: '#fff', border: 'none', fontSize: '12px' }}
                />
                <Bar dataKey="count" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Application Status Pie Chart */}
        <div className="card p-5 space-y-4 flex flex-col">
          <div>
            <h2 className="text-base font-bold text-slate-800">Application Status Mix</h2>
            <p className="text-xs text-slate-400 mt-0.5">Conversion breakdown</p>
          </div>

          <div className="flex-1 min-h-[220px]">
            {pieData.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={pieData}
                    cx="50%"
                    cy="50%"
                    innerRadius={55}
                    outerRadius={80}
                    paddingAngle={4}
                    dataKey="value"
                  >
                    {pieData.map((_, index) => (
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
                No application data to display.
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Two Column Layout: Recent Applications & Active Jobs */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Recent Applications Feed */}
        <div className="card p-5 space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div>
              <h2 className="text-base font-bold text-slate-800">Recent Applications</h2>
              <p className="text-xs text-slate-400 mt-0.5">Latest submissions for your positions</p>
            </div>
            <Link
              to="/recruiter/applications"
              className="text-xs text-indigo-600 hover:text-indigo-800 font-semibold flex items-center gap-1"
            >
              View all <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>

          {recentApps.length > 0 ? (
            <div className="divide-y divide-slate-100">
              {recentApps.map((app) => (
                <div key={app.id} className="py-3 flex items-center justify-between gap-3 hover:bg-slate-50/50 rounded-lg px-2 -mx-2 transition-colors">
                  <div className="flex items-center gap-3 min-w-0">
                    <div className="w-9 h-9 rounded-full bg-gradient-to-tr from-indigo-500 to-indigo-700 text-white font-bold text-xs flex items-center justify-center flex-shrink-0 shadow-xs">
                      {getInitials(app.candidate_name)}
                    </div>
                    <div className="min-w-0">
                      <p className="text-sm font-semibold text-slate-800 truncate">
                        {app.candidate_name}
                      </p>
                      <p className="text-xs text-slate-500 truncate">
                        Applied for <span className="font-medium text-slate-700">{app.job_title}</span>
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center gap-3 flex-shrink-0">
                    <StatusBadge status={app.status} />
                    <Link
                      to="/recruiter/applications"
                      className="p-1.5 rounded-lg text-slate-400 hover:text-indigo-600 hover:bg-indigo-50 transition-colors"
                      title="Review application"
                    >
                      <Eye className="w-4 h-4" />
                    </Link>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="text-center py-8 text-slate-400">
              <FileText className="w-8 h-8 mx-auto mb-2 opacity-40" />
              <p className="text-sm">No applications received yet.</p>
            </div>
          )}
        </div>

        {/* Active Job Offers */}
        <div className="card p-5 space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div>
              <h2 className="text-base font-bold text-slate-800">Job Postings</h2>
              <p className="text-xs text-slate-400 mt-0.5">Active vacancies and applicant counters</p>
            </div>
            <Link
              to="/recruiter/jobs"
              className="text-xs text-indigo-600 hover:text-indigo-800 font-semibold flex items-center gap-1"
            >
              Manage all <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>

          {recentJobs.length > 0 ? (
            <div className="divide-y divide-slate-100">
              {recentJobs.map((job) => (
                <div key={job.id} className="py-3 flex items-center justify-between gap-3 hover:bg-slate-50/50 rounded-lg px-2 -mx-2 transition-colors">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <p className="text-sm font-semibold text-slate-800 truncate">
                        {job.title}
                      </p>
                      <StatusBadge status={job.status} />
                    </div>
                    <div className="flex items-center gap-3 text-xs text-slate-400 mt-1">
                      <span>{job.location || 'Remote'}</span>
                      <span>•</span>
                      <span className="font-medium text-slate-600">
                        {job.applications_count || 0} candidate{job.applications_count === 1 ? '' : 's'}
                      </span>
                    </div>
                  </div>

                  <Link
                    to={`/recruiter/matching`}
                    className="flex-shrink-0 inline-flex items-center gap-1 text-xs font-semibold px-2.5 py-1.5 rounded-lg bg-indigo-50 text-indigo-700 hover:bg-indigo-100 transition-colors"
                  >
                    <Sparkles className="w-3 h-3" />
                    AI Match
                  </Link>
                </div>
              ))}
            </div>
          ) : (
            <div className="text-center py-8 text-slate-400">
              <Briefcase className="w-8 h-8 mx-auto mb-2 opacity-40" />
              <p className="text-sm">No job offers published yet.</p>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
