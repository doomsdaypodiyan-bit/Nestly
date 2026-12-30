import { useState } from 'react'
import { CheckCircle2, Clock, RefreshCw, Sparkles, Wrench } from 'lucide-react'
import { ApiClientError, classifyComplaint, confirmComplaintResolution } from '../lib/api'
import type { Complaint, ComplaintPriority, ComplaintStatus, UserRole } from '../types/nestly'

interface ComplaintListProps {
  accessToken: string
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

const PROGRESS_STEPS = ['Pending', 'Assigned', 'In Progress', 'Completed'] as const

function statusToStepIndex(status: ComplaintStatus): number {
  if (status === 'submitted' || status === 'triaged') return 0
  if (status === 'assigned') return 1
  if (status === 'in_progress') return 2
  if (status === 'resolved' || status === 'closed') return 3
  return -1
}

export function ComplaintList({
  accessToken,
  role,
  complaints,
  loading,
  error,
  onRefresh,
}: ComplaintListProps) {
  const [busyId, setBusyId] = useState<string | null>(null)
  const [actionMsg, setActionMsg] = useState<{ type: 'ok' | 'err'; text: string } | null>(null)

  async function handleClassify(complaintId: string) {
    setBusyId(complaintId)
    setActionMsg(null)
    try {
      const res = await classifyComplaint(accessToken, complaintId)
      setActionMsg({
        type: 'ok',
        text: `AI advisory (${res.source}): ${res.suggested_category} / ${res.suggested_priority} (${Math.round(res.confidence * 100)}%)${res.requires_human_review ? ' — human review recommended' : ''}.`,
      })
      onRefresh()
    } catch (err) {
      setActionMsg({
        type: 'err',
        text: err instanceof ApiClientError ? err.message : 'Classification failed.',
      })
    } finally {
      setBusyId(null)
    }
  }

  async function handleConfirmResolution(complaintId: string) {
    setBusyId(complaintId)
    setActionMsg(null)
    try {
      await confirmComplaintResolution(accessToken, complaintId, 'Confirmed via Nestly UI')
      setActionMsg({ type: 'ok', text: 'Complaint resolution confirmed and closed.' })
      onRefresh()
    } catch (err) {
      setActionMsg({
        type: 'err',
        text: err instanceof ApiClientError ? err.message : 'Confirmation failed.',
      })
    } finally {
      setBusyId(null)
    }
  }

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

      {actionMsg && (
        <div
          className={`mt-4 rounded-lg border p-3 text-xs ${
            actionMsg.type === 'ok'
              ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
              : 'border-rose-200 bg-rose-50 text-rose-700'
          }`}
        >
          {actionMsg.text}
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
              ? 'Submit your first maintenance complaint using the form above to track live repair progress.'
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

              {statusToStepIndex(item.status) >= 0 && (
                <div className="mt-3 grid grid-cols-4 gap-1.5 rounded-xl bg-slate-50 p-2.5">
                  {PROGRESS_STEPS.map((label, idx) => {
                    const activeIdx = statusToStepIndex(item.status)
                    const done = idx <= activeIdx
                    return (
                      <div key={label} className="space-y-1">
                        <div
                          className={`h-1.5 rounded-full ${
                            done ? 'bg-emerald-500' : 'bg-slate-200'
                          }`}
                        />
                        <p
                          className={`text-[10px] font-medium ${
                            done ? 'text-slate-800' : 'text-slate-400'
                          }`}
                        >
                          {label}
                        </p>
                      </div>
                    )
                  })}
                </div>
              )}

              {item.image_urls && item.image_urls.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-2">
                  {item.image_urls.map((src, idx) => (
                    <a
                      key={`${item.id}-img-${idx}`}
                      href={src}
                      target="_blank"
                      rel="noreferrer"
                      className="block h-16 w-16 overflow-hidden rounded-lg border border-slate-200 bg-slate-100"
                    >
                      <img
                        src={src}
                        alt={`Complaint attachment ${idx + 1}`}
                        className="h-full w-full object-cover"
                      />
                    </a>
                  ))}
                </div>
              )}

              {(item.ai_suggested_category || item.ai_suggested_priority) && (
                <div className="mt-2.5 rounded-lg border border-indigo-100 bg-indigo-50/60 px-3 py-2 text-xs text-indigo-900">
                  <span className="font-semibold">AI Advisory:</span>{' '}
                  {item.ai_suggested_category ?? item.category} ·{' '}
                  {item.ai_suggested_priority ?? item.priority}
                  {item.ai_confidence !== null && ` (${Math.round(item.ai_confidence * 100)}%)`}
                  {item.ai_reason ? ` — ${item.ai_reason}` : ''}
                </div>
              )}

              <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-400">
                <span className="inline-flex items-center gap-1">
                  <Clock className="h-3.5 w-3.5" />
                  {new Date(item.created_at).toLocaleString()}
                </span>
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    disabled={busyId === item.id}
                    onClick={() => void handleClassify(item.id)}
                    className="inline-flex items-center gap-1 rounded-md border border-indigo-200 bg-indigo-50 px-2 py-1 text-[11px] font-medium text-indigo-700 hover:bg-indigo-100 disabled:opacity-50"
                  >
                    <Sparkles className="h-3 w-3" />
                    AI Suggest
                  </button>
                  {item.status === 'resolved' && (
                    <button
                      type="button"
                      disabled={busyId === item.id}
                      onClick={() => void handleConfirmResolution(item.id)}
                      className="inline-flex items-center gap-1 rounded-md bg-emerald-600 px-2.5 py-1 text-[11px] font-medium text-white hover:bg-emerald-700 disabled:opacity-50"
                    >
                      <CheckCircle2 className="h-3 w-3" />
                      Confirm Resolution
                    </button>
                  )}
                  <span className="font-mono text-[11px]">ID: {item.id.slice(0, 8)}</span>
                </div>
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
