import { useState, useEffect, useRef } from 'react'
import { Menu, Bell, Search, ChevronDown, User, LogOut, Settings } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import CommandPalette from './common/CommandPalette'

const roleLabel = {
  candidate: 'Job Seeker',
  recruiter: 'Recruiter',
  admin: 'Administrator',
}

const profilePathByRole = {
  candidate: '/candidate/profile',
  recruiter: '/recruiter/profile',
  admin: '/admin/users',
}

export default function Navbar({ onMenuClick }) {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [commandPaletteOpen, setCommandPaletteOpen] = useState(false)
  const [menuOpen, setMenuOpen] = useState(false)
  const menuRef = useRef(null)

  // Listen for Cmd+K / Ctrl+K
  useEffect(() => {
    const handleKeyDown = (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
        e.preventDefault()
        setCommandPaletteOpen(prev => !prev)
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [])

  // Close profile menu on outside click / Escape
  useEffect(() => {
    if (!menuOpen) return
    const handlePointer = (e) => {
      if (menuRef.current && !menuRef.current.contains(e.target)) setMenuOpen(false)
    }
    const handleKey = (e) => { if (e.key === 'Escape') setMenuOpen(false) }
    document.addEventListener('mousedown', handlePointer)
    document.addEventListener('keydown', handleKey)
    return () => {
      document.removeEventListener('mousedown', handlePointer)
      document.removeEventListener('keydown', handleKey)
    }
  }, [menuOpen])

  const initial = (user?.full_name || user?.email || 'U')[0].toUpperCase()
  const profilePath = profilePathByRole[user?.role]

  const handleSignOut = () => {
    setMenuOpen(false)
    logout()
  }

  return (
    <>
      <header className="bg-white/85 backdrop-blur-md border-b border-slate-200 px-4 sm:px-6 py-2.5 flex items-center justify-between sticky top-0 z-20">
        <div className="flex items-center gap-3">
          <button
            onClick={onMenuClick}
            className="p-2 rounded-lg text-slate-500 hover:bg-slate-100 hover:text-slate-900 lg:hidden transition-colors"
            aria-label="Open navigation"
          >
            <Menu className="w-5 h-5" />
          </button>

          {/* Global search button triggering command palette */}
          <button
            type="button"
            onClick={() => setCommandPaletteOpen(true)}
            className="hidden md:flex items-center gap-2 bg-slate-50 hover:bg-slate-100 text-slate-500 hover:text-slate-700 rounded-lg px-3 py-1.5 text-xs w-72 border border-slate-200 transition-colors text-left"
          >
            <Search className="w-3.5 h-3.5 text-slate-400 shrink-0" />
            <span className="truncate">Search jobs, candidates, pages...</span>
            <kbd className="ml-auto kbd shrink-0">⌘K</kbd>
          </button>
        </div>

        <div className="flex items-center gap-2 sm:gap-3">
          {/* Compact role badge */}
          <span className="hidden sm:inline-flex items-center px-2.5 py-1 rounded-full text-[11px] font-semibold bg-indigo-50 text-indigo-700 border border-indigo-100">
            {roleLabel[user?.role] || 'Member'}
          </span>

          {/* Notification trigger */}
          <button
            type="button"
            className="relative icon-btn"
            aria-label="Notifications"
            title="Notifications"
          >
            <Bell className="w-4 h-4" />
          </button>

          {/* Compact profile menu */}
          <div className="relative" ref={menuRef}>
            <button
              type="button"
              onClick={() => setMenuOpen(prev => !prev)}
              aria-haspopup="menu"
              aria-expanded={menuOpen}
              className={`flex items-center gap-2 pl-1.5 pr-2 py-1 rounded-lg border transition-colors ${
                menuOpen ? 'bg-slate-50 border-slate-200' : 'border-transparent hover:bg-slate-50 hover:border-slate-200'
              }`}
            >
              <span className="w-8 h-8 rounded-lg bg-indigo-600 flex items-center justify-center text-white font-semibold text-xs shrink-0">
                {initial}
              </span>
              <span className="hidden sm:block text-left min-w-0">
                <span className="block text-xs font-semibold text-slate-900 leading-tight truncate max-w-[140px]">
                  {user?.full_name || user?.email}
                </span>
                <span className="block text-[11px] font-medium text-slate-500 capitalize leading-tight truncate max-w-[140px]">
                  {user?.role}
                </span>
              </span>
              <ChevronDown className={`w-3.5 h-3.5 text-slate-400 hidden sm:block transition-transform ${menuOpen ? 'rotate-180' : ''}`} />
            </button>

            {menuOpen && (
              <div
                role="menu"
                className="absolute right-0 mt-1.5 w-56 card shadow-lg z-30 overflow-hidden"
              >
                {/* Identity header */}
                <div className="px-3.5 py-3 border-b border-slate-100">
                  <p className="text-xs font-semibold text-slate-900 truncate">{user?.full_name || user?.email}</p>
                  <p className="text-[11px] text-slate-500 truncate mt-0.5">{user?.email}</p>
                  <span className="inline-flex items-center mt-1.5 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-indigo-50 text-indigo-700 capitalize">
                    {roleLabel[user?.role] || user?.role}
                  </span>
                </div>

                <div className="p-1.5">
                  {profilePath && (
                    <button
                      role="menuitem"
                      onClick={() => { setMenuOpen(false); navigate(profilePath) }}
                      className="w-full flex items-center gap-2.5 px-2.5 py-2 rounded-lg text-xs font-medium text-slate-700 hover:bg-slate-50 hover:text-slate-900 transition-colors"
                    >
                      <User className="w-3.5 h-3.5 text-slate-400" />
                      {user?.role === 'recruiter' ? 'Recruiter Profile' : 'Profile & CV'}
                    </button>
                  )}
                  {profilePath && (
                    <button
                      role="menuitem"
                      onClick={() => { setMenuOpen(false); navigate(profilePath) }}
                      className="w-full flex items-center gap-2.5 px-2.5 py-2 rounded-lg text-xs font-medium text-slate-700 hover:bg-slate-50 hover:text-slate-900 transition-colors"
                    >
                      <Settings className="w-3.5 h-3.5 text-slate-400" />
                      Settings
                    </button>
                  )}
                  <div className="my-1 border-t border-slate-100" />
                  <button
                    role="menuitem"
                    onClick={handleSignOut}
                    className="w-full flex items-center gap-2.5 px-2.5 py-2 rounded-lg text-xs font-medium text-rose-600 hover:bg-rose-50 transition-colors"
                  >
                    <LogOut className="w-3.5 h-3.5" />
                    Sign Out
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      </header>

      {/* Global Quick Search Command Palette */}
      <CommandPalette
        isOpen={commandPaletteOpen}
        onClose={() => setCommandPaletteOpen(false)}
      />
    </>
  )
}
