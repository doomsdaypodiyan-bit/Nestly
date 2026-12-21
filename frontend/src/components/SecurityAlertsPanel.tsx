import { useState, type FormEvent } from 'react'
import { AlertCircle, AlertTriangle, CheckCircle2, RefreshCw, ShieldAlert } from 'lucide-react'
import { ApiClientError, createSecurityAlert, updateSecurityAlertStatus } from '../lib/api'
import type { AlertSeverity, AlertStatus, AlertType, SecurityAlert } from '../types/nestly'

interface SecurityAlertsPanelProps {
  accessToken: string
  alerts: SecurityAlert[]
  loading: boolean
  onRefresh: () => void
}

const SEVERITY_STYLE: Record<AlertSeverity, string> = {
  low: 'bg-slate-100 text-slate-700',
  medium: 'bg-amber-100 text-amber-800',
  high: 'bg-orange-100 text-orange-800',
  critical: 'bg-rose-600 text-white',
}

export function SecurityAlertsPanel({
  accessToken,
  alerts,
  loading,
  onRefresh,
}: SecurityAlertsPanelProps) {
  const [title, setTitle] = useState('')
  const [alertType, setAlertType] = useState<AlertType>('suspicious_activity')
  const [severity, setSeverity] = useState<AlertSeverity>('high')
  const [location, setLocation] = useState('')
  const [description, setDescription] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [busyId, setBusyId] = useState<string | null>(null)
  const [feedback, setFeedback] = useState<{ type: 'ok' | 'err'; msg: string } | null>(null)

  async function handleCreateAlert(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    setFeedback(null)
    setSubmitting(true)
    try {
      await createSecurityAlert(accessToken, {
        title: title.trim(),
        alert_type: alertType,
        severity,
        location: location.trim(),
        description: description.trim(),
      })
      setTitle('')
      setLocation('')
      setDescription('')
      setFeedback({
        type: 'ok',
        msg: 'Security alert logged and authorized administrators notified.',
      })
      onRefresh()
    } catch (err) {
      setFeedback({
        type: 'err',
        msg: err instanceof ApiClientError ? err.message : 'Failed to submit alert.',
      })
    } finally {
      setSubmitting(false)
    }
  }

  async function handleStatusChange(id: string, nextStatus: AlertStatus) {
    setFeedback(null)
    setBusyId(id)
    try {
      await updateSecurityAlertStatus(accessToken, id, nextStatus)
      setFeedback({ type: 'ok', msg: `Incident marked '${nextStatus}'.` })
      onRefresh()
    } catch (err) {
      setFeedback({
        type: 'err',
        msg: err instanceof ApiClientError ? err.message : 'Could not update alert status.',
      })
    } finally {
      setBusyId(null)
    }
  }

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-rose-200 bg-white p-6 shadow-sm">
        <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
          <ShieldAlert className="h-4 w-4 text-rose-600" />
          Report Suspicious Activity or Emergency Alert
        </h2>
        <p className="mt-0.5 text-xs text-slate-500">
          Immediately notifies all authorized community administrators and records an incident entry.
        </p>

        {feedback && (
          <div
            className={`mt-4 flex items-start gap-2 rounded-xl border p-3 text-xs ${
              feedback.type === 'ok'
                ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
                : 'border-rose-200 bg-rose-50 text-rose-700'
            }`}
          >
            {feedback.type === 'ok' ? (
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
            ) : (
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            )}
            <span>{feedback.msg}</span>
          </div>
        )}

        <form onSubmit={handleCreateAlert} className="mt-4 grid gap-4 sm:grid-cols-3">
          <div className="sm:col-span-2">
            <label className="block text-xs font-medium text-slate-700">Incident Title</label>
            <input
              type="text"
              required
              minLength={3}
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Unauthorized vehicle at rear barrier"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700">Location</label>
            <input
              type="text"
              required
              minLength={2}
              value={location}
              onChange={(e) => setLocation(e.target.value)}
              placeholder="Main Gate / Basement B2"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700">Alert Type</label>
            <select
              value={alertType}
              onChange={(e) => setAlertType(e.target.value as AlertType)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="suspicious_activity">Suspicious Activity</option>
              <option value="emergency">Emergency</option>
              <option value="unauthorized_entry">Unauthorized Entry</option>
              <option value="fire_safety">Fire / Safety</option>
              <option value="other">Other</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700">Severity</label>
            <select
              value={severity}
              onChange={(e) => setSeverity(e.target.value as AlertSeverity)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="low">Low</option>
              <option value="medium">Medium</option>
              <option value="high">High</option>
              <option value="critical">Critical Emergency</option>
            </select>
          </div>

          <div className="sm:col-span-3">
            <label className="block text-xs font-medium text-slate-700">Incident Details</label>
            <textarea
              required
              minLength={5}
              rows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Describe individuals, vehicle details, or immediate actions taken..."
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div className="flex justify-end sm:col-span-3">
            <button
              type="submit"
              disabled={submitting}
              className="rounded-xl bg-rose-600 px-5 py-2 text-sm font-semibold text-white hover:bg-rose-700 disabled:opacity-50"
            >
              {submitting ? 'Dispatching...' : 'Broadcast security alert'}
            </button>
          </div>
        </form>
      </section>

      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <AlertTriangle className="h-4 w-4 text-amber-600" />
              Security Incident History
            </h2>
            <p className="text-xs text-slate-500">All reported incidents and resolution timeline.</p>
          </div>
          <button
            type="button"
            onClick={onRefresh}
            disabled={loading}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>

        {alerts.length === 0 ? (
          <div className="mt-5 rounded-xl border border-dashed border-slate-200 bg-slate-50 p-8 text-center text-xs text-slate-500">
            No security incidents reported.
          </div>
        ) : (
          <ul className="mt-4 space-y-3">
            {alerts.map((a) => (
              <li key={a.id} className="rounded-xl border border-slate-200 p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span
                      className={`rounded-md px-2 py-0.5 text-[10px] font-bold uppercase ${SEVERITY_STYLE[a.severity]}`}
                    >
                      {a.severity}
                    </span>
                    <span className="text-sm font-semibold text-slate-900">{a.title}</span>
                    <span className="text-xs text-slate-500">· {a.location}</span>
                  </div>
                  <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-xs font-medium capitalize text-slate-700">
                    {a.status}
                  </span>
                </div>
                <p className="mt-2 text-xs text-slate-600">{a.description}</p>
                <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400">
                  <span>
                    Reported: {new Date(a.created_at).toLocaleString()}
                    {a.resolved_at
                      ? ` · Resolved: ${new Date(a.resolved_at).toLocaleString()}`
                      : ''}
                  </span>
                  {a.status !== 'resolved' && (
                    <div className="flex gap-2">
                      {a.status === 'open' && (
                        <button
                          type="button"
                          disabled={busyId === a.id}
                          onClick={() => void handleStatusChange(a.id, 'acknowledged')}
                          className="rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1 text-xs font-medium text-amber-800"
                        >
                          Acknowledge
                        </button>
                      )}
                      <button
                        type="button"
                        disabled={busyId === a.id}
                        onClick={() => void handleStatusChange(a.id, 'resolved')}
                        className="rounded-lg bg-emerald-600 px-2.5 py-1 text-xs font-medium text-white"
                      >
                        Resolve
                      </button>
                    </div>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}
