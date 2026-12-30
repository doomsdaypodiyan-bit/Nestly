import { useMemo, useState, type ChangeEvent, type FormEvent } from 'react'
import {
  AlertCircle,
  Bot,
  Camera,
  CheckCircle2,
  DoorOpen,
  LogIn,
  LogOut,
  Search,
  ShieldAlert,
  RefreshCw,
} from 'lucide-react'
import {
  ApiClientError,
  decideVisitor,
  executeAgent,
  logVisitorGateEvent,
  registerVisitor,
} from '../lib/api'
import { compressImageFileToDataUrl } from '../lib/imageUtils'
import type {
  ApartmentRecord,
  CurrentUser,
  Visitor,
  VisitorCategory,
  VisitorStatus,
} from '../types/nestly'
import { LinkApartmentCard } from './LinkApartmentCard'

interface VisitorsPanelProps {
  accessToken: string
  user: CurrentUser
  apartments: ApartmentRecord[]
  visitors: Visitor[]
  loading: boolean
  error: string | null
  onRefresh: () => void
  onUserUpdated?: (updated: CurrentUser) => void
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

const CATEGORIES: { value: VisitorCategory; label: string }[] = [
  { value: 'guest', label: 'Guest' },
  { value: 'delivery', label: 'Delivery' },
  { value: 'cab', label: 'Cab' },
  { value: 'service_provider', label: 'Service Provider' },
  { value: 'other', label: 'Other' },
]

export function VisitorsPanel({
  accessToken,
  user,
  apartments,
  visitors,
  loading,
  error,
  onRefresh,
  onUserUpdated,
}: VisitorsPanelProps) {
  const defaultExpected = new Date(Date.now() + 5 * 60 * 1000).toISOString().slice(0, 16)
  const defaultExpiry = new Date(Date.now() + 4 * 60 * 60 * 1000).toISOString().slice(0, 16)

  const [apartmentId, setApartmentId] = useState(apartments[0]?.id ?? '')
  const [visitorName, setVisitorName] = useState('')
  const [mobileNumber, setMobileNumber] = useState('')
  const [category, setCategory] = useState<VisitorCategory>('guest')
  const [residentName, setResidentName] = useState('')
  const [vehicleNumber, setVehicleNumber] = useState('')
  const [photoUrl, setPhotoUrl] = useState('')
  const [purpose, setPurpose] = useState('')
  const [expectedAt, setExpectedAt] = useState(defaultExpected)
  const [expiryAt, setExpiryAt] = useState(defaultExpiry)

  const [searchQuery, setSearchQuery] = useState('')
  const [filterCategory, setFilterCategory] = useState<'all' | VisitorCategory>('all')
  const [filterStatus, setFilterStatus] = useState<'all' | VisitorStatus>('all')
  const [filterDate, setFilterDate] = useState('')

  const [submitting, setSubmitting] = useState(false)
  const [actionBusyId, setActionBusyId] = useState<string | null>(null)
  const [feedback, setFeedback] = useState<{ type: 'ok' | 'err'; msg: string } | null>(null)
  const [aiScanBusy, setAiScanBusy] = useState(false)
  const [aiScanResult, setAiScanResult] = useState<string | null>(null)

  async function handleAnomalyScan() {
    setAiScanBusy(true)
    try {
      const res = await executeAgent(accessToken, 'Check visitor anomalies at the gate')
      setAiScanResult(`[${res.specialist_agent}] ${res.final_response}`)
    } catch (err) {
      setAiScanResult(err instanceof ApiClientError ? err.message : 'Anomaly scan failed.')
    } finally {
      setAiScanBusy(false)
    }
  }

  const selectedApt = apartmentId || apartments[0]?.id || ''
  const canRegister = user.role === 'resident' || user.role === 'security' || user.role === 'admin'

  const filteredVisitors = useMemo(() => {
    const q = searchQuery.trim().toLowerCase()
    return visitors.filter((v) => {
      if (filterCategory !== 'all' && v.visitor_category !== filterCategory) return false
      if (filterStatus !== 'all' && v.status !== filterStatus) return false
      if (filterDate && v.expected_at.slice(0, 10) !== filterDate) return false
      if (q) {
        const hay = [
          v.visitor_name,
          v.resident_name ?? '',
          v.apartment_label ?? '',
          v.mobile_number ?? '',
          v.entry_reference ?? '',
          v.vehicle_number ?? '',
          v.purpose,
        ]
          .join(' ')
          .toLowerCase()
        if (!hay.includes(q)) return false
      }
      return true
    })
  }, [visitors, searchQuery, filterCategory, filterStatus, filterDate])

  async function handlePhotoUpload(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0]
    if (!file) return
    setFeedback(null)
    try {
      const encoded = await compressImageFileToDataUrl(file, 360, 0.72)
      setPhotoUrl(encoded)
    } catch (err) {
      setFeedback({
        type: 'err',
        msg: err instanceof Error ? err.message : 'Unable to attach visitor photo.',
      })
    } finally {
      e.target.value = ''
    }
  }

  async function handleRegister(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    setFeedback(null)
    if (!selectedApt) {
      setFeedback({ type: 'err', msg: 'Select a host apartment.' })
      return
    }
    setSubmitting(true)
    try {
      const created = await registerVisitor(accessToken, {
        host_apartment_id: selectedApt,
        visitor_name: visitorName.trim(),
        mobile_number: mobileNumber.trim() || undefined,
        visitor_category: category,
        resident_name: residentName.trim() || undefined,
        vehicle_number: vehicleNumber.trim() || undefined,
        photo_url: photoUrl.trim() || undefined,
        purpose: purpose.trim(),
        expected_at: new Date(expectedAt).toISOString(),
        expiry_at: new Date(expiryAt).toISOString(),
      })
      setVisitorName('')
      setMobileNumber('')
      setResidentName('')
      setVehicleNumber('')
      setPhotoUrl('')
      setPurpose('')
      setFeedback({
        type: 'ok',
        msg: `Visitor registered (${created.entry_reference ?? 'pending approval'}) — host resident notified.`,
      })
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
            Gate control policy: Entry is only authorized by FastAPI after host resident approval
            and before expiry; duplicate active entries are automatically blocked.
          </span>
        </div>
      )}

      {canRegister && (
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-semibold text-slate-900">Register Visitor</h2>
              <p className="mt-1 text-xs text-slate-500">
                Creates a unique entry reference and sends an instant approval alert to unit
                residents.
              </p>
            </div>
            {(user.role === 'security' || user.role === 'admin') && (
              <button
                type="button"
                disabled={aiScanBusy}
                onClick={() => void handleAnomalyScan()}
                className="inline-flex items-center gap-1.5 rounded-xl border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
              >
                <Bot className="h-3.5 w-3.5" />
                {aiScanBusy ? 'Scanning...' : 'Security Agent Anomaly Scan'}
              </button>
            )}
          </div>

          {aiScanResult && (
            <div className="mt-3 rounded-xl border border-indigo-200 bg-indigo-50/50 px-3.5 py-2.5 text-xs text-indigo-900">
              {aiScanResult}
            </div>
          )}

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

          {user.role === 'resident' && apartments.length === 0 && onUserUpdated && (
            <LinkApartmentCard accessToken={accessToken} onLinked={onUserUpdated} />
          )}

          <form onSubmit={handleRegister} className="mt-4 grid gap-4 sm:grid-cols-3">
            <div>
              <label className="block text-xs font-medium text-slate-700">Host Apartment</label>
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
              <label className="block text-xs font-medium text-slate-700">Visitor Category</label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value as VisitorCategory)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                {CATEGORIES.map((c) => (
                  <option key={c.value} value={c.value}>
                    {c.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700">Visitor Full Name</label>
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

            <div>
              <label className="block text-xs font-medium text-slate-700">Mobile Number</label>
              <input
                type="text"
                value={mobileNumber}
                onChange={(e) => setMobileNumber(e.target.value)}
                placeholder="+1-555-0190"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700">Resident Name</label>
              <input
                type="text"
                value={residentName}
                onChange={(e) => setResidentName(e.target.value)}
                placeholder="Aarav Mehta"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700">
                Vehicle Number (optional)
              </label>
              <input
                type="text"
                value={vehicleNumber}
                onChange={(e) => setVehicleNumber(e.target.value)}
                placeholder="KA-01-AB-1234"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm uppercase"
              />
            </div>

            <div className="sm:col-span-2">
              <label className="block text-xs font-medium text-slate-700">Purpose of Visit</label>
              <input
                type="text"
                required
                minLength={3}
                value={purpose}
                onChange={(e) => setPurpose(e.target.value)}
                placeholder="Guest visit / courier delivery / AC maintenance"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div className="flex items-end gap-2">
              <label className="inline-flex w-full cursor-pointer items-center justify-center gap-1.5 rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-100">
                <Camera className="h-3.5 w-3.5" />
                {photoUrl ? 'Photo Attached' : 'Visitor Photo (opt)'}
                <input
                  type="file"
                  accept="image/*"
                  onChange={(e) => void handlePhotoUpload(e)}
                  className="hidden"
                />
              </label>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700">Expected Arrival</label>
              <input
                type="datetime-local"
                required
                value={expectedAt}
                onChange={(e) => setExpectedAt(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700">Pass Expires At</label>
              <input
                type="datetime-local"
                required
                value={expiryAt}
                onChange={(e) => setExpiryAt(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div className="flex items-end justify-end">
              <button
                type="submit"
                disabled={submitting || apartments.length === 0}
                className="w-full rounded-xl bg-slate-900 px-4 py-2.5 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
              >
                {submitting ? 'Registering...' : 'Register visitor'}
              </button>
            </div>
          </form>
        </section>
      )}

      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              Visitor Directory &amp; Gate Log ({filteredVisitors.length})
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">
              {user.role === 'resident'
                ? 'Approve or reject visitors requesting entry to your unit.'
                : 'Search by visitor, resident, unit, phone, or entry reference.'}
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

        <div className="mt-4 grid gap-2.5 sm:grid-cols-4">
          <div className="relative sm:col-span-2">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-400" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search name, mobile, unit, NST ref..."
              className="w-full rounded-lg border border-slate-300 py-1.5 pl-8 pr-3 text-xs"
            />
          </div>
          <select
            value={filterCategory}
            onChange={(e) => setFilterCategory(e.target.value as 'all' | VisitorCategory)}
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
          >
            <option value="all">All Categories</option>
            {CATEGORIES.map((c) => (
              <option key={c.value} value={c.value}>
                {c.label}
              </option>
            ))}
          </select>
          <div className="flex gap-2">
            <select
              value={filterStatus}
              onChange={(e) => setFilterStatus(e.target.value as 'all' | VisitorStatus)}
              className="w-1/2 rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-xs"
            >
              <option value="all">All Status</option>
              <option value="pending">Pending</option>
              <option value="approved">Approved</option>
              <option value="checked_in">Inside</option>
              <option value="checked_out">Checked Out</option>
              <option value="rejected">Rejected</option>
            </select>
            <input
              type="date"
              value={filterDate}
              onChange={(e) => setFilterDate(e.target.value)}
              className="w-1/2 rounded-lg border border-slate-300 px-2 py-1.5 text-xs"
            />
          </div>
        </div>

        {error && (
          <div className="mt-4 rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">
            {error}
          </div>
        )}

        {filteredVisitors.length === 0 ? (
          <div className="mt-6 rounded-xl border border-dashed border-slate-200 bg-slate-50 p-8 text-center">
            <DoorOpen className="mx-auto h-7 w-7 text-slate-400" />
            <p className="mt-2 text-sm font-medium text-slate-700">No matching visitor records</p>
          </div>
        ) : (
          <ul className="mt-5 space-y-3">
            {filteredVisitors.map((v) => (
              <li key={v.id} className="rounded-xl border border-slate-200 p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-3">
                    {v.photo_url && (
                      <img
                        src={v.photo_url}
                        alt={v.visitor_name}
                        className="h-11 w-11 rounded-lg border border-slate-200 object-cover"
                      />
                    )}
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="text-sm font-semibold text-slate-900">{v.visitor_name}</p>
                        <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-slate-700">
                          {v.visitor_category.replace('_', ' ')}
                        </span>
                        {v.entry_reference && (
                          <span className="rounded border border-indigo-200 bg-indigo-50 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-indigo-700">
                            {v.entry_reference}
                          </span>
                        )}
                      </div>
                      <p className="text-xs text-slate-500">
                        {v.apartment_label ?? 'Unit'}
                        {v.resident_name ? ` (${v.resident_name})` : ''} · {v.purpose}
                        {v.mobile_number ? ` · ${v.mobile_number}` : ''}
                        {v.vehicle_number ? ` · ${v.vehicle_number}` : ''}
                      </p>
                    </div>
                  </div>
                  <span
                    className={`rounded-full border px-2.5 py-0.5 text-xs font-medium capitalize ${VISITOR_STATUS_STYLE[v.status]}`}
                  >
                    {v.status.replace('_', ' ')}
                  </span>
                </div>

                <div className="mt-2 flex flex-wrap gap-3 text-[11px] text-slate-500">
                  <span>
                    Window: {new Date(v.expected_at).toLocaleString()} →{' '}
                    {new Date(v.expiry_at).toLocaleString()}
                  </span>
                  {v.checked_in_at && (
                    <span className="text-sky-700">
                      In: {new Date(v.checked_in_at).toLocaleString()}
                    </span>
                  )}
                  {v.checked_out_at && (
                    <span>Out: {new Date(v.checked_out_at).toLocaleString()}</span>
                  )}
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
