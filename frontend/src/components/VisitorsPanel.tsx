import { useState, type FormEvent } from 'react'
import { AlertCircle, CheckCircle2, DoorOpen, LogIn, LogOut, RefreshCw, ShieldAlert } from 'lucide-react'
import { ApiClientError, decideVisitor, logVisitorGateEvent, registerVisitor } from '../lib/api'
import type { ApartmentRecord, CurrentUser, Visitor, VisitorStatus } from '../types/nestly'

interface VisitorsPanelProps {
  accessToken: string
  user: CurrentUser
  apartments: ApartmentRecord[]
  visitors: Visitor[]
  loading: boolean
  error: string | null
  onRefresh: () => void
}

const VISITOR_STATUS_STYLE: Record<VisitorStatus, string> = {
  pending: 'bg-amber-50 text-amber-700 border-amber-200',
  approved: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  rejected: 'bg-rose-50 text-rose-700 border-rose-200',
  expired: 'bg-slate-100 text-slate-600 border-slate-200',
  cancelled: 'bg-slate-100 text-slate-500 border-slate-200',
  checked_in: 'bg-sky-50 text-sky-700 border-sky-200',
  checked_out: 'bg-slate-100 text-slate-700 border-slate-200',
}

export function VisitorsPanel({
  accessToken,
  user,
  apartments,
  visitors,
  loading,
  error,
  onRefresh,
}: VisitorsPanelProps) {
  const defaultExpected = new Date(Date.now() + 30 * 60 * 1000).toISOString().slice(0, 16)
  const defaultExpiry = new Date(Date.now() + 4 * 60 * 60 * 1000).toISOString().slice(0, 16)

  const [apartmentId, setApartmentId] = useState(apartments[0]?.id ?? '')
  const [visitorName, setVisitorName] = useState('')
  const [purpose, setPurpose] = useState('')
  const [expectedAt, setExpectedAt] = useState(defaultExpected)
  const [expiryAt, setExpiryAt] = useState(defaultExpiry)
  const [submitting, setSubmitting] = useState(false)
  const [actionBusyId, setActionBusyId] = useState<string | null>(null)
  const [feedback, setFeedback] = useState<{ type: 'ok' | 'err'; msg: string } | null>(null)

  const selectedApt = apartmentId || apartments[0]?.id || ''
  const canRegister = user.role === 'resident' || user.role === 'security' || user.role === 'admin'

  async function handleRegister(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    setFeedback(null)
    if (!selectedApt) {
      setFeedback({ type: 'err', msg: 'Select a host apartment.' })
      return
    }
    setSubmitting(true)
    try {
      await registerVisitor(accessToken, {
        host_apartment_id: selectedApt,
        visitor_name: visitorName.trim(),
        purpose: purpose.trim(),
        expected_at: new Date(expectedAt).toISOString(),
        expiry_at: new Date(expiryAt).toISOString(),
      })
      setVisitorName('')
      setPurpose('')
      setFeedback({ type: 'ok', msg: 'Visitor registered (status: pending resident approval).' })
      onRefresh()
    } catch (err) {
      setFeedback({
        type: 'err',
        msg: err instanceof ApiClientError ? err.message : 'Failed to register visitor.',
      })
    } finally {
      setSubmitting(false)
    }
  }

  async function handleDecision(id: string, decision: 'approved' | 'rejected') {
    setFeedback(null)
    setActionBusyId(id)
    try {
      await decideVisitor(accessToken, id, decision)
      setFeedback({ type: 'ok', msg: `Visitor marked ${decision}.` })
      onRefresh()
    } catch (err) {
      setFeedback({
        type: 'err',
        msg: err instanceof ApiClientError ? err.message : 'Failed to record decision.',
      })
    } finally {
      setActionBusyId(null)
    }
  }

  async function handleGateEvent(id: string, eventType: 'entry' | 'exit') {
    setFeedback(null)
    setActionBusyId(id)
    try {
      await logVisitorGateEvent(accessToken, id, eventType)
      setFeedback({
        type: 'ok',
        msg: eventType === 'entry' ? 'Gate entry logged.' : 'Gate exit logged.',
      })
      onRefresh()
    } catch (err) {
      setFeedback({
        type: 'err',
        msg: err instanceof ApiClientError ? err.message : `Failed to log ${eventType}.`,
      })
    } finally {
      setActionBusyId(null)
    }
  }

  return (
    <div className="space-y-6">
      {user.role === 'security' && (
        <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
          <span>
            Gate control rule: Entry is only authorized by FastAPI after an authenticated host
            resident approves the visitor and before the pass expires.
          </span>
        </div>
      )}

      {canRegister && (
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-base font-semibold text-slate-900">Register visitor</h2>
          <p className="mt-1 text-xs text-slate-500">
            New registrations enter as <strong>pending</strong> until approved by the host resident.
          </p>

          {feedback && (
            <div
              className={`mt-4 flex items-start gap-2 rounded-lg border p-3 text-sm ${
                feedback.type === 'ok'
                  ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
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

          <form onSubmit={handleRegister} className="mt-4 grid gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-slate-700">Host apartment</label>
              <select
                value={selectedApt}
                onChange={(e) => setApartmentId(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                {apartments.map((apt) => (
                  <option key={apt.id} value={apt.id}>
                    Block {apt.block} · Unit {apt.unit_number}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700">Visitor name</label>
              <input
                type="text"
                required
                minLength={2}
                value={visitorName}
                onChange={(e) => setVisitorName(e.target.value)}
                placeholder="Rohan Kapoor"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div className="sm:col-span-2">
              <label className="block text-xs font-medium text-slate-700">Purpose of visit</label>
              <input
                type="text"
                required
                minLength={3}
                value={purpose}
                onChange={(e) => setPurpose(e.target.value)}
                placeholder="Guest visit / appliance delivery"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700">Expected arrival</label>
              <input
                type="datetime-local"
                required
                value={expectedAt}
                onChange={(e) => setExpectedAt(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700">Pass expires at</label>
              <input
                type="datetime-local"
                required
                value={expiryAt}
                onChange={(e) => setExpiryAt(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div className="flex justify-end sm:col-span-2">
              <button
                type="submit"
                disabled={submitting || apartments.length === 0}
                className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
              >
                {submitting ? 'Registering...' : 'Register visitor'}
              </button>
            </div>
          </form>
        </section>
      )}

      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-base font-semibold text-slate-900">Visitor requests &amp; gate log</h2>
            <p className="mt-0.5 text-xs text-slate-500">
              {user.role === 'resident'
                ? 'Approve or reject visitors for your unit.'
                : 'Live visitor authorization status.'}
            </p>
          </div>
          <button
            type="button"
            onClick={onRefresh}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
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

        {visitors.length === 0 ? (
          <div className="mt-6 rounded-xl border border-dashed border-slate-200 bg-slate-50 p-8 text-center">
            <DoorOpen className="mx-auto h-7 w-7 text-slate-400" />
            <p className="mt-2 text-sm font-medium text-slate-700">No visitor records yet</p>
          </div>
        ) : (
          <ul className="mt-5 space-y-3">
            {visitors.map((v) => (
              <li key={v.id} className="rounded-xl border border-slate-200 p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <p className="text-sm font-semibold text-slate-900">{v.visitor_name}</p>
                    <p className="text-xs text-slate-500">
                      {v.apartment_label ?? 'Unit'} · {v.purpose}
                    </p>
                  </div>
                  <span
                    className={`rounded-full border px-2.5 py-0.5 text-xs font-medium capitalize ${VISITOR_STATUS_STYLE[v.status]}`}
                  >
                    {v.status.replace('_', ' ')}
                  </span>
                </div>

                <div className="mt-2 text-xs text-slate-500">
                  Window: {new Date(v.expected_at).toLocaleString()} →{' '}
                  {new Date(v.expiry_at).toLocaleString()}
                </div>

                {user.role === 'resident' && v.status === 'pending' && (
                  <div className="mt-3 flex gap-2">
                    <button
                      type="button"
                      disabled={actionBusyId === v.id}
                      onClick={() => void handleDecision(v.id, 'approved')}
                      className="rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-700 disabled:opacity-50"
                    >
                      Approve entry
                    </button>
                    <button
                      type="button"
                      disabled={actionBusyId === v.id}
                      onClick={() => void handleDecision(v.id, 'rejected')}
                      className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-1.5 text-xs font-medium text-rose-700 hover:bg-rose-100 disabled:opacity-50"
                    >
                      Reject
                    </button>
                  </div>
                )}

                {user.role === 'security' && (
                  <div className="mt-3 flex gap-2">
                    <button
                      type="button"
                      disabled={actionBusyId === v.id || v.status !== 'approved'}
                      onClick={() => void handleGateEvent(v.id, 'entry')}
                      className="inline-flex items-center gap-1 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-40"
                    >
                      <LogIn className="h-3.5 w-3.5" />
                      Log entry
                    </button>
                    <button
                      type="button"
                      disabled={actionBusyId === v.id || v.status !== 'checked_in'}
                      onClick={() => void handleGateEvent(v.id, 'exit')}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40"
                    >
                      <LogOut className="h-3.5 w-3.5" />
                      Log exit
                    </button>
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}
