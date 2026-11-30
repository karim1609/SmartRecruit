export default function StatCard({ icon: Icon, label, value, color = 'indigo', sub }) {
  const styles = {
    indigo: { bg: 'bg-indigo-50 border-indigo-100 text-indigo-600' },
    green: { bg: 'bg-emerald-50 border-emerald-100 text-emerald-600' },
    amber: { bg: 'bg-amber-50 border-amber-100 text-amber-600' },
    red: { bg: 'bg-rose-50 border-rose-100 text-rose-600' },
    blue: { bg: 'bg-sky-50 border-sky-100 text-sky-600' },
    violet: { bg: 'bg-violet-50 border-violet-100 text-violet-600' },
  }

  const theme = styles[color] || styles.indigo

  return (
    <div className="card p-4 sm:p-5">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">{label}</p>
          <p className="text-2xl font-bold text-slate-900 mt-1.5 tracking-tight tabular-nums truncate">
            {value ?? '0'}
          </p>
          {sub && <p className="text-xs text-slate-500 mt-1">{sub}</p>}
        </div>
        {Icon && (
          <div className={`p-2.5 rounded-lg border ${theme.bg} shrink-0`}>
            <Icon className="w-4 h-4" />
          </div>
        )}
      </div>
    </div>
  )
}
