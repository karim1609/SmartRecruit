import { Outlet, Link } from 'react-router-dom'
import { ShieldCheck, Zap } from 'lucide-react'

export default function AuthLayout() {
  return (
    <div className="min-h-screen bg-slate-50 flex flex-col justify-center relative overflow-hidden">
      {/* Header bar */}
      <header className="absolute top-0 left-0 right-0 py-6 px-6 sm:px-12 flex items-center justify-between z-10">
        <Link to="/" className="flex items-center gap-3 group">
          <img
            src="/logo.png"
            alt="SmartRecruit Logo"
            className="w-10 h-10 rounded-lg object-cover"
          />
          <span className="text-lg font-semibold tracking-tight text-slate-900">
            SmartRecruit
          </span>
        </Link>
        <div className="hidden sm:flex items-center gap-6 text-sm text-slate-500 font-medium">
          <span className="flex items-center gap-1.5"><ShieldCheck className="w-4 h-4 text-emerald-500" /> Enterprise Grade</span>
          <span className="flex items-center gap-1.5"><Zap className="w-4 h-4 text-indigo-500" /> AI Matched</span>
        </div>
      </header>

      {/* Main card */}
      <div className="w-full max-w-md mx-auto px-4 py-20 relative z-10">
        <div className="card p-8 sm:p-10">
          <Outlet />
        </div>

        {/* Footer info */}
        <p className="text-center text-xs text-slate-500 mt-6">
          &copy; {new Date().getFullYear()} SmartRecruit Inc. Secure talent intelligence platform.
        </p>
      </div>
    </div>
  )
}
