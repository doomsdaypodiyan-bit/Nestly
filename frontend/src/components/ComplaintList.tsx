import { Clock, RefreshCw, Wrench } from 'lucide-react'
import type { Complaint, ComplaintPriority, ComplaintStatus, UserRole } from '../types/nestly'

interface ComplaintListProps {
  role: UserRole
  complaints: Complaint[]
  loading: boolean
  error: string | null
  onRefresh: () => void
}

const STATUS_STYLES: Record<ComplaintStatus, string> = {
  submitted: 'bg-sky-50 text-sky-700 border-sky-200',
  triaged: 'bg-violet-50 text-violet-700 border-violet-200',
  assigned: 'bg-amber-50 text-amber-700 border-amber-200',
  in_progress: 'bg-orange-50 text-orange-700 border-orange-200',
  resolved: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  closed: 'bg-slate-100 text-slate-600 border-slate-200',
  rejected: 'bg-rose-50 text-rose-700 border-rose-200',
}

const PRIORITY_STYLES: Record<ComplaintPriority, string> = {
  low: 'bg-slate-100 text-slate-700',
  medium: 'bg-blue-50 text-blue-700',
  high: 'bg-amber-100 text-amber-800',
  urgent: 'bg-rose-100 text-rose-800',
}

export function ComplaintList({
  role,
  complaints,
  loading,
  error,
  onRefresh,
}: ComplaintListProps) {
  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
      <div className="flex items-center justify-between gap-4">
        <div>
          <h2 className="text-base font-semibold text-slate-900">
            {role === 'admin' ? 'All community complaints' : 'Your submitted complaints'}
          </h2>
          <p className="mt-0.5 text-xs text-slate-500">
            {role === 'admin'
              ? 'Admin view: showing complaints across all units.'
              : 'Resident isolation enforced by backend & RLS.'}
          </p>
        </div>

        <button
          type="button"
          onClick={onRefresh}
          disabled={loading}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-50 disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      {error && (
        <div className="mt-4 rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {loading && complaints.length === 0 ? (
        <div className="mt-6 space-y-3">
          <div className="h-20 animate-pulse rounded-xl bg-slate-100" />
          <div className="h-20 animate-pulse rounded-xl bg-slate-100" />
        </div>
      ) : complaints.length === 0 ? (
        <div className="mt-6 rounded-xl border border-dashed border-slate-200 bg-slate-50 p-8 text-center">
          <Wrench className="mx-auto h-7 w-7 text-slate-400" />
          <p className="mt-2 text-sm font-medium text-slate-700">No complaints recorded yet</p>
          <p className="mt-1 text-xs text-slate-500">
            {role === 'resident'
              ? 'Submit your first complaint using the form above to verify the Supabase vertical slice.'
              : 'Resident complaints will appear here as they are submitted.'}
          </p>
        </div>
      ) : (
        <ul className="mt-5 space-y-3">
          {complaints.map((item) => (
            <li
              key={item.id}
              className="rounded-xl border border-slate-200 p-4 transition hover:border-slate-300"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-medium capitalize text-slate-800">
                    {item.category.replace('_', ' ')}
                  </span>
                  {item.apartment_label && (
                    <span className="text-xs font-medium text-slate-600">
                      {item.apartment_label}
                    </span>
                  )}
                  <span
                    className={`rounded-md px-2 py-0.5 text-xs font-medium capitalize ${PRIORITY_STYLES[item.priority]}`}
                  >
                    {item.priority}
                  </span>
                </div>

                <span
                  className={`rounded-full border px-2.5 py-0.5 text-xs font-medium capitalize ${STATUS_STYLES[item.status]}`}
                >
                  {item.status.replace('_', ' ')}
                </span>
              </div>

              <p className="mt-2.5 text-sm text-slate-800">{item.description}</p>

              <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-400">
                <span className="inline-flex items-center gap-1">
                  <Clock className="h-3.5 w-3.5" />
                  {new Date(item.created_at).toLocaleString()}
                </span>
                <span className="font-mono text-[11px]">ID: {item.id.slice(0, 8)}</span>
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
