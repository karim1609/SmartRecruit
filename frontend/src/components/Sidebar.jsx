import { NavLink } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import {
  LayoutDashboard, User, Briefcase, FileText, Building2,
  Users, LogOut, BrainCircuit
} from 'lucide-react'

const candidateNav = [
  { to: '/candidate/dashboard', icon: LayoutDashboard, label: 'Overview' },
  { to: '/candidate/profile', icon: User, label: 'CV & Profile' },
  { to: '/candidate/jobs', icon: Briefcase, label: 'Explore Jobs' },
  { to: '/candidate/applications', icon: FileText, label: 'My Applications' },
]

const recruiterNav = [
  { to: '/recruiter/dashboard', icon: LayoutDashboard, label: 'Overview' },
  { to: '/recruiter/profile', icon: User, label: 'Recruiter Profile' },
  { to: '/recruiter/companies', icon: Building2, label: 'Companies' },
  { to: '/recruiter/jobs', icon: Briefcase, label: 'Job Listings' },
  { to: '/recruiter/applications', icon: FileText, label: 'Candidate Pipeline' },
  { to: '/recruiter/matching', icon: BrainCircuit, label: 'AI Match Engine' },
]

const adminNav = [
  { to: '/admin/dashboard', icon: LayoutDashboard, label: 'Analytics' },
  { to: '/admin/users', icon: Users, label: 'User Directory' },
  { to: '/admin/companies', icon: Building2, label: 'Organizations' },
  { to: '/admin/jobs', icon: Briefcase, label: 'All Job Offers' },
  { to: '/admin/applications', icon: FileText, label: 'All Applications' },
]

const navByRole = {
  candidate: candidateNav,
  recruiter: recruiterNav,
  admin: adminNav,
}

export default function Sidebar({ onClose }) {
  const { user, logout } = useAuth()
  const navItems = navByRole[user?.role] || []

  return (
    <aside className="flex flex-col w-64 bg-slate-900 border-r border-slate-800 text-slate-300 h-full select-none">
      {/* Brand Logo */}
      <div className="flex items-center gap-3 px-5 py-4 border-b border-slate-800/80">
        <img
          src="/logo.png"
          alt="SmartRecruit Logo"
          className="w-9 h-9 rounded-lg object-cover shrink-0"
        />
        <div className="min-w-0">
          <span className="text-[15px] font-semibold text-white tracking-tight flex items-center gap-1.5">
            SmartRecruit
            <span className="text-[10px] bg-indigo-500/15 text-indigo-300 font-semibold px-1.5 py-0.5 rounded border border-indigo-500/25">PRO</span>
          </span>
          <p className="text-[11px] text-slate-400 leading-none mt-1">Talent Engine</p>
        </div>
      </div>

      {/* Navigation */}
      <div className="flex-1 px-3 py-4 overflow-y-auto">
        <p className="px-3 mb-2 section-label text-slate-500">Main Navigation</p>
        <nav className="space-y-0.5" aria-label="Primary">
          {navItems.map(({ to, icon: Icon, label }) => (
            <NavLink
              key={to}
              to={to}
              onClick={onClose}
              className={({ isActive }) =>
                `group flex items-center gap-3 px-3 py-2 rounded-lg text-[13px] font-medium transition-colors duration-150 ${
                  isActive
                    ? 'bg-indigo-600 text-white'
                    : 'text-slate-400 hover:bg-white/[0.06] hover:text-slate-100'
                }`
              }
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span className="truncate">{label}</span>
            </NavLink>
          ))}
        </nav>
      </div>

      {/* User profile & Logout */}
      <div className="p-3 border-t border-slate-800/80 bg-slate-950/30">
        <div className="flex items-center gap-3 px-2 py-2 mb-2 rounded-lg bg-white/[0.04] border border-white/[0.06]">
          <div className="w-8 h-8 rounded-lg bg-indigo-600/20 border border-indigo-500/25 flex items-center justify-center font-semibold text-xs text-indigo-300 shrink-0">
            {(user?.full_name || user?.email || 'U')[0].toUpperCase()}
          </div>
          <div className="overflow-hidden flex-1 min-w-0">
            <p className="text-xs font-semibold text-white truncate">{user?.full_name || user?.email}</p>
            <p className="text-[10px] text-slate-400 capitalize truncate">{user?.role} account</p>
          </div>
        </div>

        <button
          onClick={logout}
          className="flex items-center justify-center gap-2 w-full py-2 px-3 rounded-lg text-xs font-semibold text-rose-400 hover:bg-rose-500/10 hover:text-rose-300 border border-transparent hover:border-rose-500/20 transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-rose-500/30"
        >
          <LogOut className="w-3.5 h-3.5" />
          Sign Out
        </button>
      </div>
    </aside>
  )
}
