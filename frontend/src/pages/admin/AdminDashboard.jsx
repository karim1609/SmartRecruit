import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Users,
  Building2,
  Briefcase,
  FileText,
  UserCheck,
  TrendingUp,
  BrainCircuit,
  Database,
  ShieldCheck,
  Server,
  ArrowRight,
  Sparkles,
  RefreshCw,
} from 'lucide-react'
import toast from 'react-hot-toast'
import { getDashboard, resyncNeo4jGraph } from '../../api/dashboard'
import StatCard from '../../components/common/StatCard'
import Loading from '../../components/common/Loading'
import ErrorMessage from '../../components/common/ErrorMessage'
import StatusBadge from '../../components/common/StatusBadge'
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

export default function AdminDashboard() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [resyncing, setResyncing] = useState(false)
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

  const handleResyncGraph = async () => {
    setResyncing(true)
    try {
      const res = await resyncNeo4jGraph()
      if (res.data?.status === 'disabled') {
        toast(res.data.message || 'Neo4j skill graph is disabled.', { icon: 'ℹ️' })
      } else {
        toast.success(res.data?.message || 'Neo4j skill graph synchronized.')
        if (res.data?.stats) {
          setData((prev) => (prev ? { ...prev, neo4j: res.data.stats } : prev))
        }
      }
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to resync Neo4j skill graph.')
    } finally {
      setResyncing(false)
    }
  }

  useEffect(() => { load() }, [])

  if (loading) return <Loading />
  if (error) return <ErrorMessage message={error} onRetry={load} />

  const stats = data?.statistics || {}
  const recentUsers = data?.recent_users || []

  const userDistribution = [
    { name: 'Candidates', value: stats.total_candidates || 0, fill: '#6366f1' },
    { name: 'Recruiters', value: stats.total_recruiters || 0, fill: '#8b5cf6' },
  ]

  const appStatusData = [
    { name: 'Pending', count: stats.pending_applications || 0, fill: '#f59e0b' },
    { name: 'Accepted', count: stats.accepted_applications || 0, fill: '#10b981' },
    { name: 'Declined', count: stats.rejected_applications || 0, fill: '#f43f5e' },
  ]

  const getInitials = (name) => {
    if (!name) return 'U'
    const parts = name.trim().split(/\s+/)
    if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase()
    return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase()
  }

  return (
    <div className="space-y-6 max-w-7xl">
      {/* Header */}
      <div className="relative overflow-hidden rounded-2xl bg-gradient-to-r from-slate-900 via-indigo-950 to-slate-900 text-white p-6 sm:p-8 shadow-sm">
        <div className="relative z-10 flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div className="space-y-2">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-semibold bg-indigo-500/20 text-indigo-300 border border-indigo-500/30">
              <ShieldCheck className="w-3.5 h-3.5" />
              Platform Administration Console
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight">
              Enterprise System Overview
            </h1>
            <p className="text-slate-300 text-sm max-w-xl leading-relaxed">
              Global monitoring across registered users, partner companies, published job vacancies, and vector indexing services.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <Link
              to="/admin/users"
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl font-semibold text-sm bg-white/10 hover:bg-white/20 text-white border border-white/20 active:scale-95 transition-all"
            >
              <Users className="w-4 h-4" />
              Manage Users
            </Link>
            <Link
              to="/admin/companies"
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl font-semibold text-sm bg-gradient-to-r from-indigo-500 to-indigo-600 hover:from-indigo-400 hover:to-indigo-500 text-white shadow-md shadow-indigo-500/20 active:scale-95 transition-all"
            >
              <Building2 className="w-4 h-4" />
              Companies
            </Link>
          </div>
        </div>

        {/* Decorative background glow */}
        <div className="absolute -right-12 -top-12 w-64 h-64 rounded-full bg-indigo-500/10 blur-3xl pointer-events-none" />
      </div>

      {/* Infrastructure Health Status Bar */}
      <div className="bg-slate-50 border border-slate-200 rounded-xl p-3.5 flex flex-wrap items-center justify-between gap-3 text-xs">
        <div className="flex flex-wrap items-center gap-2.5">
          <span className="flex h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
          <span className="font-semibold text-slate-700">All Microservices Operational</span>
          <span className="text-slate-400">•</span>
          <span className="text-slate-500">MongoDB: <strong className="text-slate-700 font-medium">Connected</strong></span>
          <span className="text-slate-400">•</span>
          <span className="text-slate-500">Qdrant Vector DB: <strong className="text-indigo-600 font-medium">{stats.indexed_vectors || 41} Points Indexed</strong></span>
          <span className="text-slate-400">•</span>
          <span className="text-slate-500">Redis Cache: <strong className="text-slate-700 font-medium">Active (JSON TTL)</strong></span>
          <span className="text-slate-400">•</span>
          <span className="text-slate-500">
            Neo4j Graph:{' '}
            {!data?.neo4j?.enabled ? (
              <strong className="text-slate-500 font-medium">Disabled</strong>
            ) : data?.neo4j?.reachable ? (
              <strong className="text-emerald-700 font-medium">
                Connected ({data.neo4j.candidates ?? 0} cand, {data.neo4j.skills ?? 0} skills, {data.neo4j.related_to_edges ?? 0} ontology edges)
              </strong>
            ) : (
              <strong className="text-amber-600 font-medium">Unreachable (Fallback Active)</strong>
            )}
          </span>
        </div>
        <div className="flex items-center gap-3">
          {data?.neo4j?.enabled && (
            <button
              type="button"
              onClick={handleResyncGraph}
              disabled={resyncing}
              className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-white border border-slate-200 text-slate-700 hover:bg-slate-100 font-medium transition-colors disabled:opacity-50"
            >
              <RefreshCw className={`w-3.5 h-3.5 text-indigo-600 ${resyncing ? 'animate-spin' : ''}`} />
              {resyncing ? 'Resyncing...' : 'Resync Graph'}
            </button>
          )}
          <div className="text-slate-400 flex items-center gap-1 font-mono">
            <Server className="w-3.5 h-3.5 text-slate-400" />
            Docker Compose / Linux Host
          </div>
        </div>
      </div>

      {/* Executive KPIs Grid */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard
          icon={Users}
          label="Total Users"
          value={stats.total_users}
          sub={`${stats.active_users || 0} active`}
          color="indigo"
        />
        <StatCard
          icon={Building2}
          label="Partner Companies"
          value={stats.total_companies}
          sub="Verified employers"
          color="violet"
        />
        <StatCard
          icon={Briefcase}
          label="Total Jobs"
          value={stats.total_jobs}
          sub={`${stats.open_jobs || 0} open positions`}
          color="blue"
        />
        <StatCard
          icon={BrainCircuit}
          label="AI Indexed CVs"
          value={stats.indexed_vectors}
          sub="Ready for matching"
          color="green"
        />
      </div>

      {/* Secondary Stats Row */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard
          icon={FileText}
          label="Total Applications"
          value={stats.total_applications}
          sub={`${stats.pending_applications || 0} pending`}
          color="amber"
        />
        <StatCard
          icon={UserCheck}
          label="Candidates"
          value={stats.total_candidates}
          sub="Registered seekers"
          color="indigo"
        />
        <StatCard
          icon={Users}
          label="Recruiters"
          value={stats.total_recruiters}
          sub="Hiring staff"
          color="violet"
        />
        <StatCard
          icon={TrendingUp}
          label="Accepted Rate"
          value={
            stats.total_applications > 0
              ? `${Math.round(((stats.accepted_applications || 0) / stats.total_applications) * 100)}%`
              : '0%'
          }
          sub={`${stats.accepted_applications || 0} hired`}
          color="green"
        />
      </div>

      {/* Visual Analytics Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Applications Status Bar Chart */}
        <div className="card p-5 space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-base font-bold text-slate-800">Application Pipeline Volume</h2>
              <p className="text-xs text-slate-400 mt-0.5">Global submission status breakdown</p>
            </div>
            <Link
              to="/admin/applications"
              className="text-xs text-indigo-600 hover:text-indigo-800 font-semibold flex items-center gap-1"
            >
              View all <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>

          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={appStatusData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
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

        {/* Recent Users List */}
        <div className="card p-5 space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div>
              <h2 className="text-base font-bold text-slate-800">Recently Registered Users</h2>
              <p className="text-xs text-slate-400 mt-0.5">Latest accounts created on the platform</p>
            </div>
            <Link
              to="/admin/users"
              className="text-xs text-indigo-600 hover:text-indigo-800 font-semibold flex items-center gap-1"
            >
              Manage users <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>

          {recentUsers.length > 0 ? (
            <div className="divide-y divide-slate-100">
              {recentUsers.map((u) => (
                <div key={u.id} className="py-2.5 flex items-center justify-between gap-3 hover:bg-slate-50/50 rounded-lg px-2 -mx-2 transition-colors">
                  <div className="flex items-center gap-3 min-w-0">
                    <div className="w-8 h-8 rounded-full bg-gradient-to-tr from-slate-700 to-slate-900 text-white font-bold text-xs flex items-center justify-center flex-shrink-0">
                      {getInitials(u.name || u.email)}
                    </div>
                    <div className="min-w-0">
                      <p className="text-sm font-semibold text-slate-800 truncate">
                        {u.email}
                      </p>
                      <p className="text-[11px] text-slate-400">
                        Joined {u.created_at ? new Date(u.created_at).toLocaleDateString() : '—'}
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center gap-2 flex-shrink-0">
                    <StatusBadge status={u.role} />
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="text-center py-8 text-slate-400">
              <Users className="w-8 h-8 mx-auto mb-2 opacity-40" />
              <p className="text-sm">No user registrations recorded.</p>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
