import { FileText } from 'lucide-react'

/**
 * Meaningful empty state: slate icon, explanatory copy, optional primary CTA.
 */
export default function EmptyState({
  icon: Icon = FileText,
  title = 'Nothing here yet',
  description,
  action,
  className = '',
}) {
  return (
    <div className={`flex flex-col items-center justify-center text-center px-6 py-12 ${className}`}>
      <div className="w-12 h-12 rounded-xl bg-slate-100 border border-slate-200 flex items-center justify-center mb-4">
        <Icon className="w-5 h-5 text-slate-500" strokeWidth={1.5} />
      </div>
      <h3 className="text-sm font-semibold text-slate-800">{title}</h3>
      {description && <p className="text-xs text-slate-500 mt-1 max-w-sm leading-relaxed">{description}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  )
}
