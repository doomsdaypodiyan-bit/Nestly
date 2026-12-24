import { useEffect, useMemo, useState, type FormEvent } from 'react'
import {
  AlertCircle,
  Bell,
  Bot,
  Calendar,
  CalendarDays,
  CheckCircle2,
  Clock,
  DollarSign,
  Info,
  MapPin,
  Plus,
  RefreshCw,
  Send,
  ShieldCheck,
  Trash2,
  Users,
  XCircle,
} from 'lucide-react'
import {
  ApiClientError,
  cancelBooking,
  createBooking,
  createFacility,
  deactivateFacility,
  decideBookingApproval,
  executeAgent,
  fetchFacilityAvailability,
  fetchFacilityWeeklyAvailability,
  sendBookingReminder,
  updateFacility,
} from '../lib/api'
import type {
  Booking,
  BookingStatus,
  CurrentUser,
  Facility,
  FacilityAvailability,
  FacilityWeeklyAvailability,
} from '../types/nestly'

interface FacilitiesPanelProps {
  accessToken: string
  user: CurrentUser
  facilities: Facility[]
  bookings: Booking[]
  loading: boolean
  error: string | null
  onRefresh: () => void
}

const BOOKING_STATUS_BADGE: Record<BookingStatus, string> = {
  pending_approval: 'border-amber-200 bg-amber-50 text-amber-800',
  confirmed: 'border-emerald-200 bg-emerald-50 text-emerald-700',
  rejected: 'border-rose-200 bg-rose-50 text-rose-700',
  cancelled: 'border-slate-200 bg-slate-100 text-slate-600',
  completed: 'border-indigo-200 bg-indigo-50 text-indigo-700',
}

const CATEGORY_GRADIENT: Record<string, string> = {
  hall: 'from-indigo-600 to-violet-700',
  sports: 'from-emerald-600 to-teal-700',
  fitness: 'from-orange-500 to-rose-600',
  swimming: 'from-sky-500 to-blue-700',
  guest_room: 'from-amber-600 to-orange-700',
  coworking: 'from-slate-700 to-slate-900',
  clubhouse: 'from-indigo-700 to-slate-900',
}

export function FacilitiesPanel({
  accessToken,
  user,
  facilities,
  bookings,
  loading,
  error,
  onRefresh,
}: FacilitiesPanelProps) {
  const todayStr = new Date().toISOString().slice(0, 10)
  const tomorrowStr = new Date(Date.now() + 24 * 60 * 60 * 1000).toISOString().slice(0, 10)

  const [categoryFilter, setCategoryFilter] = useState<string>('all')
  const [facilityId, setFacilityId] = useState(facilities[0]?.id ?? '')
  const [targetDate, setTargetDate] = useState(tomorrowStr)
  const [selectedSlot, setSelectedSlot] = useState<{ start_at: string; end_at: string; label: string } | null>(
    null,
  )
  const [participantsCount, setParticipantsCount] = useState('2')
  const [purpose, setPurpose] = useState('')
  const [reviewStep, setReviewStep] = useState(false)

  const [availability, setAvailability] = useState<FacilityAvailability | null>(null)
  const [weeklyAvailability, setWeeklyAvailability] = useState<FacilityWeeklyAvailability | null>(null)
  const [bookingTab, setBookingTab] = useState<'upcoming' | 'completed' | 'cancelled'>('upcoming')
  const [aiBookPrompt, setAiBookPrompt] = useState('')
  const [aiBookBusy, setAiBookBusy] = useState(false)
  const [aiBookMsg, setAiBookMsg] = useState<string | null>(null)

  async function handleAiBook(e: FormEvent) {
    e.preventDefault()
    if (!aiBookPrompt.trim()) return
    setAiBookBusy(true)
    try {
      const res = await executeAgent(accessToken, aiBookPrompt.trim())
      setAiBookMsg(`[${res.specialist_agent} · ${res.final_status}] ${res.final_response}`)
      onRefresh()
    } catch (err) {
      setAiBookMsg(err instanceof ApiClientError ? err.message : 'Booking assistant failed.')
    } finally {
      setAiBookBusy(false)
    }
  }

  // Admin management state
  const [showAdminCreate, setShowAdminCreate] = useState(false)
  const [newName, setNewName] = useState('')
  const [newCat, setNewCat] = useState('sports')
  const [newLocation, setNewLocation] = useState('')
  const [newDesc, setNewDesc] = useState('')
  const [newCapacity, setNewCapacity] = useState('10')
  const [newOpen, setNewOpen] = useState('06:00')
  const [newClose, setNewClose] = useState('22:00')
  const [newDuration, setNewDuration] = useState('60')
  const [newCharge, setNewCharge] = useState('0')
  const [newRules, setNewRules] = useState('Standard community etiquette applies.')
  const [newRequiresApproval, setNewRequiresApproval] = useState(false)
  const [blockDateInput, setBlockDateInput] = useState('')

  const [submitting, setSubmitting] = useState(false)
  const [busyId, setBusyId] = useState<string | null>(null)
  const [feedback, setFeedback] = useState<{ type: 'ok' | 'err'; msg: string } | null>(null)

  const activeFacilities = useMemo(() => facilities.filter((f) => f.active), [facilities])
  const categories = useMemo(
    () => ['all', ...Array.from(new Set(activeFacilities.map((f) => f.category)))],
    [activeFacilities],
  )
  const visibleFacilities = useMemo(
    () =>
      activeFacilities.filter(
        (f) => categoryFilter === 'all' || f.category === categoryFilter,
      ),
    [activeFacilities, categoryFilter],
  )

  const selectedFacility =
    facilities.find((f) => f.id === facilityId) ?? visibleFacilities[0] ?? facilities[0] ?? null
  const selectedFacilityId = selectedFacility?.id ?? ''

  useEffect(() => {
    if (!selectedFacilityId || !targetDate) return
    setSelectedSlot(null)
    setReviewStep(false)
    void fetchFacilityAvailability(accessToken, selectedFacilityId, targetDate)
      .then(setAvailability)
      .catch(() => setAvailability(null))
  }, [accessToken, selectedFacilityId, targetDate, bookings])

  useEffect(() => {
    if (!selectedFacilityId) return
    void fetchFacilityWeeklyAvailability(accessToken, selectedFacilityId, todayStr)
      .then(setWeeklyAvailability)
      .catch(() => setWeeklyAvailability(null))
  }, [accessToken, selectedFacilityId, todayStr, bookings, facilities])

  const nowMs = Date.now()
  const filteredBookings = useMemo(() => {
    return bookings.filter((b) => {
      const endMs = new Date(b.end_at).getTime()
      if (bookingTab === 'upcoming') {
        return (
          (b.status === 'confirmed' || b.status === 'pending_approval') && endMs >= nowMs
        )
      }
      if (bookingTab === 'completed') {
        return b.status === 'completed' || (b.status === 'confirmed' && endMs < nowMs)
      }
      return b.status === 'cancelled' || b.status === 'rejected'
    })
  }, [bookings, bookingTab, nowMs])

  const pendingApprovalBookings = useMemo(
    () => bookings.filter((b) => b.status === 'pending_approval'),
    [bookings],
  )

  async function handleConfirmBooking() {
    if (!selectedFacility || !selectedSlot) return
    setFeedback(null)
    const count = Number(participantsCount)
    if (!Number.isInteger(count) || count < 1 || count > selectedFacility.capacity) {
      setFeedback({
        type: 'err',
        msg: `Participants must be between 1 and ${selectedFacility.capacity}.`,
      })
      return
    }
    setSubmitting(true)
    try {
      const created = await createBooking(accessToken, {
        facility_id: selectedFacility.id,
        start_at: selectedSlot.start_at,
        end_at: selectedSlot.end_at,
        participants_count: count,
        purpose: purpose.trim() || undefined,
      })
      setPurpose('')
      setSelectedSlot(null)
      setReviewStep(false)
      setFeedback({
        type: 'ok',
        msg:
          created.status === 'pending_approval'
            ? `Booking ${created.booking_reference ?? ''} submitted and awaiting admin approval.`
            : `Booking ${created.booking_reference ?? ''} confirmed! Notification recorded.`,
      })
      onRefresh()
    } catch (err) {
      setFeedback({
        type: 'err',
        msg: err instanceof ApiClientError ? err.message : 'Failed to confirm booking.',
      })
    } finally {
      setSubmitting(false)
    }
  }

  async function handleCancel(bookingId: string) {
    setFeedback(null)
    setBusyId(bookingId)
    try {
      await cancelBooking(accessToken, bookingId)
      setFeedback({ type: 'ok', msg: 'Booking cancelled and resident notified.' })
      onRefresh()
    } catch (err) {
      setFeedback({
        type: 'err',
        msg: err instanceof ApiClientError ? err.message : 'Failed to cancel booking.',
      })
    } finally {
      setBusyId(null)
    }
  }

  async function handleReminder(bookingId: string) {
    setFeedback(null)
    setBusyId(bookingId)
    try {
      const res = await sendBookingReminder(accessToken, bookingId)
      setFeedback({
        type: 'ok',
        msg: `Booking reminder sent via ${res.channel} (simulated email sink).`,
      })
      onRefresh()
    } catch (err) {
      setFeedback({
        type: 'err',
        msg: err instanceof ApiClientError ? err.message : 'Failed to send reminder.',
      })
    } finally {
      setBusyId(null)
    }
  }

  async function handleBookingDecision(bookingId: string, decision: 'approved' | 'rejected') {
    setFeedback(null)
    setBusyId(bookingId)
    try {
      await decideBookingApproval(accessToken, bookingId, decision)
      setFeedback({ type: 'ok', msg: `Booking ${decision} and resident notified.` })
      onRefresh()
    } catch (err) {
      setFeedback({
        type: 'err',
        msg: err instanceof ApiClientError ? err.message : 'Failed to process approval.',
      })
    } finally {
      setBusyId(null)
    }
  }

  async function handleCreateFacility(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    setFeedback(null)
    setSubmitting(true)
    try {
      await createFacility(accessToken, {
        name: newName.trim(),
        category: newCat,
        location: newLocation.trim() || 'Community Amenity Wing',
        description: newDesc.trim(),
        capacity: Number(newCapacity) || 10,
        opening_hours: { open: newOpen, close: newClose },
        booking_duration_minutes: Number(newDuration) || 60,
        booking_charge: Number(newCharge) || 0,
        booking_rules: newRules.trim(),
        requires_approval: newRequiresApproval,
      })
      setNewName('')
      setNewLocation('')
      setNewDesc('')
      setShowAdminCreate(false)
      setFeedback({ type: 'ok', msg: 'Facility added to community catalogue.' })
      onRefresh()
    } catch (err) {
      setFeedback({
        type: 'err',
        msg: err instanceof ApiClientError ? err.message : 'Failed to create facility.',
      })
    } finally {
      setSubmitting(false)
    }
  }

  async function handleToggleBlockDate() {
    if (!selectedFacility || !blockDateInput) return
    setFeedback(null)
    const exists = selectedFacility.blocked_dates.includes(blockDateInput)
    const updatedDates = exists
      ? selectedFacility.blocked_dates.filter((d) => d !== blockDateInput)
      : [...selectedFacility.blocked_dates, blockDateInput]
    try {
      await updateFacility(accessToken, selectedFacility.id, { blocked_dates: updatedDates })
      setBlockDateInput('')
      setFeedback({
        type: 'ok',
        msg: exists ? 'Date unblocked.' : `Blocked ${blockDateInput} on ${selectedFacility.name}.`,
      })
      onRefresh()
    } catch (err) {
      setFeedback({
        type: 'err',
        msg: err instanceof ApiClientError ? err.message : 'Failed to update blocked dates.',
      })
    }
  }

  async function handleDeactivateFacility(id: string) {
    setFeedback(null)
    try {
      await deactivateFacility(accessToken, id)
      setFeedback({ type: 'ok', msg: 'Facility removed from active bookings.' })
      onRefresh()
    } catch (err) {
      setFeedback({
        type: 'err',
        msg: err instanceof ApiClientError ? err.message : 'Failed to remove facility.',
      })
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">
            Community Facility Booking Management
          </h1>
          <p className="text-xs text-slate-500">
            Real-time availability, slot reservation, policy checks, and conflict prevention backed by PostgreSQL.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {user.role === 'admin' && (
            <button
              type="button"
              onClick={() => setShowAdminCreate((prev) => !prev)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-3.5 py-2 text-xs font-medium text-white hover:bg-slate-800"
            >
              <Plus className="h-3.5 w-3.5" />
              {showAdminCreate ? 'Close Form' : 'Add Facility'}
            </button>
          )}
          <button
            type="button"
            onClick={onRefresh}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>
      </div>

      {feedback && (
        <div
          className={`flex items-start gap-2 rounded-xl border p-3.5 text-xs ${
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

      {user.role === 'admin' && showAdminCreate && (
        <form
          onSubmit={handleCreateFacility}
          className="grid gap-4 rounded-2xl border border-indigo-200 bg-indigo-50/40 p-6 sm:grid-cols-4"
        >
          <div className="sm:col-span-2">
            <label className="block text-xs font-medium text-slate-700">Facility Name</label>
            <input
              type="text"
              required
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="Indoor Badminton Court 2"
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700">Category</label>
            <select
              value={newCat}
              onChange={(e) => setNewCat(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
            >
              <option value="clubhouse">Clubhouse</option>
              <option value="sports">Sports Court</option>
              <option value="fitness">Gymnasium</option>
              <option value="swimming">Swimming Pool</option>
              <option value="hall">Community Hall</option>
              <option value="guest_room">Guest Room</option>
              <option value="coworking">Co-Working</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700">Location</label>
            <input
              type="text"
              required
              value={newLocation}
              onChange={(e) => setNewLocation(e.target.value)}
              placeholder="Sports Pavilion · Level 1"
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
            />
          </div>
          <div className="sm:col-span-2">
            <label className="block text-xs font-medium text-slate-700">Description</label>
            <input
              type="text"
              value={newDesc}
              onChange={(e) => setNewDesc(e.target.value)}
              placeholder="Facilities & amenities overview"
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
            />
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="block text-xs font-medium text-slate-700">Capacity</label>
              <input
                type="number"
                min={1}
                value={newCapacity}
                onChange={(e) => setNewCapacity(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">Charge ($)</label>
              <input
                type="number"
                min={0}
                step="0.5"
                value={newCharge}
                onChange={(e) => setNewCharge(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
              />
            </div>
          </div>
          <div className="grid grid-cols-3 gap-2">
            <div>
              <label className="block text-xs font-medium text-slate-700">Open</label>
              <input
                type="time"
                value={newOpen}
                onChange={(e) => setNewOpen(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-1.5 py-1.5 text-xs"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">Close</label>
              <input
                type="time"
                value={newClose}
                onChange={(e) => setNewClose(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-1.5 py-1.5 text-xs"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">Mins</label>
              <input
                type="number"
                min={15}
                step={15}
                value={newDuration}
                onChange={(e) => setNewDuration(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-xs"
              />
            </div>
          </div>
          <div className="sm:col-span-3">
            <label className="block text-xs font-medium text-slate-700">Booking Rules</label>
            <input
              type="text"
              value={newRules}
              onChange={(e) => setNewRules(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs"
            />
          </div>
          <div className="flex items-end justify-between gap-2">
            <label className="flex items-center gap-1.5 text-xs text-slate-700">
              <input
                type="checkbox"
                checked={newRequiresApproval}
                onChange={(e) => setNewRequiresApproval(e.target.checked)}
              />
              Approval req.
            </label>
            <button
              type="submit"
              disabled={submitting}
              className="rounded-xl bg-slate-900 px-4 py-2 text-xs font-medium text-white"
            >
              Save
            </button>
          </div>
        </form>
      )}

      {/* AI Booking Assistant */}
      <section className="rounded-2xl border border-indigo-200 bg-indigo-50/50 p-4 shadow-xs">
        <form onSubmit={(e) => void handleAiBook(e)} className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-800">
            <Bot className="h-4 w-4" />
            AI Booking Assistant
          </span>
          <input
            value={aiBookPrompt}
            onChange={(e) => setAiBookPrompt(e.target.value)}
            placeholder="e.g. Check availability for tennis court tomorrow or Book tennis court tomorrow 16:00-17:00"
            className="min-w-64 flex-1 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs"
          />
          <button
            type="submit"
            disabled={aiBookBusy || !aiBookPrompt.trim()}
            className="inline-flex items-center gap-1 rounded-xl bg-slate-900 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
          >
            <Send className="h-3 w-3" />
            {aiBookBusy ? 'Checking...' : 'Run'}
          </button>
        </form>
        {aiBookMsg && (
          <p className="mt-2 rounded-lg bg-white px-3 py-2 text-xs text-slate-700">{aiBookMsg}</p>
        )}
      </section>

      {/* Facility Discovery Catalogue */}
      <section className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-semibold text-slate-900">Available Facilities</h2>
          <div className="flex flex-wrap gap-1.5">
            {categories.map((cat) => (
              <button
                key={cat}
                type="button"
                onClick={() => setCategoryFilter(cat)}
                className={`rounded-full px-3 py-1 text-xs font-medium capitalize transition ${
                  categoryFilter === cat
                    ? 'bg-slate-900 text-white'
                    : 'border border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
                }`}
              >
                {cat.replace('_', ' ')}
              </button>
            ))}
          </div>
        </div>

        {visibleFacilities.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-slate-200 bg-white p-8 text-center text-xs text-slate-500">
            No active facilities seeded yet. Run <code className="rounded bg-slate-100 px-1">seed_community.py</code>.
          </div>
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {visibleFacilities.map((f) => {
              const selected = f.id === selectedFacilityId
              const gradient = CATEGORY_GRADIENT[f.category] ?? 'from-slate-700 to-slate-900'
              return (
                <div
                  key={f.id}
                  onClick={() => setFacilityId(f.id)}
                  className={`cursor-pointer overflow-hidden rounded-2xl border bg-white shadow-xs transition ${
                    selected
                      ? 'border-slate-900 ring-2 ring-slate-900/10'
                      : 'border-slate-200 hover:border-slate-300'
                  }`}
                >
                  <div className={`relative h-24 bg-gradient-to-br ${gradient} p-4 text-white`}>
                    {f.image_urls[0] && (
                      <img
                        src={f.image_urls[0]}
                        alt={f.name}
                        className="absolute inset-0 h-full w-full object-cover opacity-35"
                      />
                    )}
                    <div className="relative flex items-start justify-between gap-2">
                      <span className="rounded-full bg-white/20 px-2.5 py-0.5 text-[10px] font-semibold uppercase backdrop-blur-xs">
                        {f.category.replace('_', ' ')}
                      </span>
                      <span className="rounded-full bg-slate-950/60 px-2.5 py-0.5 text-[10px] font-semibold">
                        {f.booking_charge > 0 ? `$${f.booking_charge.toFixed(0)}` : 'Free'}
                      </span>
                    </div>
                    <h3 className="relative mt-3 truncate text-sm font-bold">{f.name}</h3>
                  </div>

                  <div className="space-y-2 p-4 text-xs">
                    <p className="line-clamp-2 text-slate-600">{f.description}</p>
                    <div className="flex flex-wrap gap-3 text-[11px] text-slate-500">
                      <span className="inline-flex items-center gap-1">
                        <MapPin className="h-3 w-3" />
                        {f.location}
                      </span>
                      <span className="inline-flex items-center gap-1">
                        <Users className="h-3 w-3" />
                        Max {f.capacity}
                      </span>
                      <span className="inline-flex items-center gap-1">
                        <Clock className="h-3 w-3" />
                        {f.opening_hours.open ?? '06:00'}–{f.opening_hours.close ?? '22:00'} UTC
                      </span>
                    </div>
                    <div className="flex items-center justify-between pt-1">
                      <span className="text-[11px] font-medium text-indigo-600">
                        {selected ? 'Selected for booking' : 'Click to check availability →'}
                      </span>
                      {user.role === 'admin' && (
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation()
                            void handleDeactivateFacility(f.id)
                          }}
                          className="rounded p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                          title="Deactivate facility"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      )}
                    </div>
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </section>

      {/* Selected Facility Details + Weekly Calendar + Slot Reservation */}
      {selectedFacility && (
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="grid gap-6 lg:grid-cols-5">
            <div className="space-y-4 lg:col-span-2">
              <div>
                <h2 className="text-base font-semibold text-slate-900">{selectedFacility.name}</h2>
                <p className="mt-1 text-xs text-slate-600">{selectedFacility.description}</p>
              </div>

              <dl className="grid grid-cols-2 gap-3 rounded-xl bg-slate-50 p-4 text-xs">
                <div>
                  <dt className="text-[10px] uppercase text-slate-400">Location</dt>
                  <dd className="font-semibold text-slate-800">{selectedFacility.location}</dd>
                </div>
                <div>
                  <dt className="text-[10px] uppercase text-slate-400">Timings (UTC)</dt>
                  <dd className="font-semibold text-slate-800">
                    {selectedFacility.opening_hours.open ?? '06:00'} –{' '}
                    {selectedFacility.opening_hours.close ?? '22:00'}
                  </dd>
                </div>
                <div>
                  <dt className="text-[10px] uppercase text-slate-400">Max Capacity</dt>
                  <dd className="font-semibold text-slate-800">{selectedFacility.capacity} guests</dd>
                </div>
                <div>
                  <dt className="text-[10px] uppercase text-slate-400">Slot Duration</dt>
                  <dd className="font-semibold text-slate-800">
                    {selectedFacility.booking_duration_minutes} mins
                  </dd>
                </div>
                <div>
                  <dt className="text-[10px] uppercase text-slate-400">Charge</dt>
                  <dd className="flex items-center gap-0.5 font-semibold text-slate-800">
                    <DollarSign className="h-3 w-3" />
                    {selectedFacility.booking_charge > 0
                      ? `${selectedFacility.booking_charge.toFixed(2)}`
                      : 'Free for residents'}
                  </dd>
                </div>
                <div>
                  <dt className="text-[10px] uppercase text-slate-400">Policy</dt>
                  <dd className="font-semibold text-slate-800">
                    {selectedFacility.requires_approval ? 'Admin Approval' : 'Instant Confirm'} ·{' '}
                    {selectedFacility.min_cancel_hours}h cancel notice
                  </dd>
                </div>
              </dl>

              <div className="rounded-xl border border-slate-200 p-3.5 text-xs text-slate-600">
                <p className="flex items-center gap-1.5 font-semibold text-slate-800">
                  <Info className="h-3.5 w-3.5 text-indigo-600" />
                  Booking Rules
                </p>
                <p className="mt-1">{selectedFacility.booking_rules}</p>
              </div>

              {user.role === 'admin' && (
                <div className="rounded-xl border border-amber-200 bg-amber-50/50 p-3.5 text-xs">
                  <p className="font-semibold text-amber-900">Admin: Block / Unblock Date</p>
                  <div className="mt-2 flex gap-2">
                    <input
                      type="date"
                      value={blockDateInput}
                      onChange={(e) => setBlockDateInput(e.target.value)}
                      className="flex-1 rounded-lg border border-amber-300 bg-white px-2.5 py-1 text-xs"
                    />
                    <button
                      type="button"
                      onClick={() => void handleToggleBlockDate()}
                      className="rounded-lg bg-amber-700 px-3 py-1 font-medium text-white"
                    >
                      Toggle
                    </button>
                  </div>
                  {selectedFacility.blocked_dates.length > 0 && (
                    <p className="mt-2 text-[11px] text-amber-800">
                      Blocked: {selectedFacility.blocked_dates.join(', ')}
                    </p>
                  )}
                </div>
              )}
            </div>

            <div className="space-y-4 lg:col-span-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="flex items-center gap-1.5 text-sm font-semibold text-slate-900">
                  <CalendarDays className="h-4 w-4 text-indigo-600" />
                  Weekly Availability &amp; Time Slots
                </h3>
                <input
                  type="date"
                  min={todayStr}
                  value={targetDate}
                  onChange={(e) => setTargetDate(e.target.value)}
                  className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
                />
              </div>

              {weeklyAvailability && (
                <div className="grid grid-cols-7 gap-1.5">
                  {weeklyAvailability.days.map((d) => {
                    const active = d.date === targetDate
                    const dt = new Date(`${d.date}T00:00:00Z`)
                    return (
                      <button
                        key={d.date}
                        type="button"
                        onClick={() => setTargetDate(d.date)}
                        className={`rounded-xl border p-2 text-center text-[11px] transition ${
                          active
                            ? 'border-slate-900 bg-slate-900 text-white'
                            : d.is_blocked_date
                              ? 'border-rose-200 bg-rose-50 text-rose-700'
                              : d.available_slots > 0
                                ? 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
                                : 'border-slate-200 bg-slate-100 text-slate-400'
                        }`}
                      >
                        <p className="font-semibold">
                          {dt.toLocaleDateString(undefined, { weekday: 'short', timeZone: 'UTC' })}
                        </p>
                        <p className="text-[10px] opacity-80">{d.date.slice(5)}</p>
                        <p className="mt-1 text-[10px] font-medium">
                          {d.is_blocked_date ? 'Blocked' : `${d.available_slots} free`}
                        </p>
                      </button>
                    )
                  })}
                </div>
              )}

              <div>
                <p className="mb-2 text-xs font-medium text-slate-600">
                  Available slots on {targetDate} (UTC):
                </p>
                {availability?.is_blocked_date ? (
                  <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs text-rose-700">
                    This date is marked unavailable by community management.
                  </div>
                ) : !availability || availability.time_slots.length === 0 ? (
                  <div className="rounded-xl border border-dashed border-slate-200 p-4 text-xs text-slate-500">
                    Loading dynamic slots from backend...
                  </div>
                ) : (
                  <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
                    {availability.time_slots.map((slot) => {
                      const picked = selectedSlot?.start_at === slot.start_at
                      return (
                        <button
                          key={slot.start_at}
                          type="button"
                          disabled={!slot.available || user.role !== 'resident'}
                          onClick={() => {
                            setSelectedSlot(slot)
                            setReviewStep(false)
                          }}
                          className={`rounded-xl border px-3 py-2 text-left text-xs transition ${
                            picked
                              ? 'border-emerald-600 bg-emerald-600 text-white'
                              : slot.available
                                ? 'border-slate-200 bg-white text-slate-800 hover:border-slate-400'
                                : 'cursor-not-allowed border-slate-100 bg-slate-100 text-slate-400'
                          }`}
                        >
                          <p className="font-semibold">{slot.label}</p>
                          <p className="text-[10px] opacity-80">
                            {slot.available ? 'Available' : slot.status_reason ?? 'Unavailable'}
                          </p>
                        </button>
                      )
                    })}
                  </div>
                )}
              </div>

              {user.role === 'resident' && selectedSlot && (
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                  {!reviewStep ? (
                    <div className="grid gap-3 sm:grid-cols-3">
                      <div>
                        <label className="block text-xs font-medium text-slate-700">
                          Participants (max {selectedFacility.capacity})
                        </label>
                        <input
                          type="number"
                          min={1}
                          max={selectedFacility.capacity}
                          value={participantsCount}
                          onChange={(e) => setParticipantsCount(e.target.value)}
                          className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
                        />
                      </div>
                      <div className="sm:col-span-2">
                        <label className="block text-xs font-medium text-slate-700">
                          Description / Purpose (optional)
                        </label>
                        <input
                          type="text"
                          value={purpose}
                          onChange={(e) => setPurpose(e.target.value)}
                          placeholder="Badminton doubles / Birthday gathering"
                          className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
                        />
                      </div>
                      <div className="flex justify-end sm:col-span-3">
                        <button
                          type="button"
                          onClick={() => setReviewStep(true)}
                          className="rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800"
                        >
                          Review Booking Details →
                        </button>
                      </div>
                    </div>
                  ) : (
                    <div className="space-y-3 text-xs">
                      <p className="font-semibold text-slate-900">Review &amp; Confirm Reservation</p>
                      <div className="grid gap-2 rounded-lg bg-white p-3 sm:grid-cols-2">
                        <p>
                          <strong>Facility:</strong> {selectedFacility.name}
                        </p>
                        <p>
                          <strong>Slot:</strong> {targetDate} · {selectedSlot.label}
                        </p>
                        <p>
                          <strong>Participants:</strong> {participantsCount}
                        </p>
                        <p>
                          <strong>Charge:</strong>{' '}
                          {selectedFacility.booking_charge > 0
                            ? `$${selectedFacility.booking_charge.toFixed(2)}`
                            : 'Free'}
                        </p>
                        {purpose && (
                          <p className="sm:col-span-2">
                            <strong>Purpose:</strong> {purpose}
                          </p>
                        )}
                      </div>
                      <div className="flex justify-end gap-2">
                        <button
                          type="button"
                          onClick={() => setReviewStep(false)}
                          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 font-medium text-slate-700"
                        >
                          Edit
                        </button>
                        <button
                          type="button"
                          disabled={submitting}
                          onClick={() => void handleConfirmBooking()}
                          className="rounded-xl bg-emerald-600 px-4 py-1.5 font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                        >
                          {submitting
                            ? 'Confirming...'
                            : selectedFacility.requires_approval
                              ? 'Submit for Approval'
                              : 'Confirm Booking'}
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        </section>
      )}

      {user.role === 'admin' && pendingApprovalBookings.length > 0 && (
        <section className="rounded-2xl border border-amber-200 bg-amber-50/40 p-6 shadow-sm">
          <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
            <ShieldCheck className="h-4 w-4 text-amber-700" />
            Bookings Awaiting Admin Approval ({pendingApprovalBookings.length})
          </h2>
          <ul className="mt-4 space-y-2.5">
            {pendingApprovalBookings.map((b) => (
              <li
                key={b.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-200 bg-white p-3.5 text-xs"
              >
                <div>
                  <p className="font-semibold text-slate-900">
                    {b.facility_name ?? 'Facility'} · {b.booking_reference ?? b.id.slice(0, 8)}
                  </p>
                  <p className="text-slate-600">
                    {new Date(b.start_at).toUTCString()} ({b.participants_count} participants)
                    {b.purpose ? ` · ${b.purpose}` : ''}
                  </p>
                </div>
                <div className="flex gap-2">
                  <button
                    type="button"
                    disabled={busyId === b.id}
                    onClick={() => void handleBookingDecision(b.id, 'approved')}
                    className="rounded-lg bg-emerald-600 px-3 py-1.5 font-medium text-white"
                  >
                    Approve
                  </button>
                  <button
                    type="button"
                    disabled={busyId === b.id}
                    onClick={() => void handleBookingDecision(b.id, 'rejected')}
                    className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-1.5 font-medium text-rose-700"
                  >
                    Reject
                  </button>
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}

      {/* Booking Management & History */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              {user.role === 'admin' ? 'All Community Reservations' : 'Your Bookings & History'}
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">
              Double bookings are prevented at both FastAPI and Postgres exclusion constraints.
            </p>
          </div>
          <div className="flex gap-1.5">
            {(
              [
                { key: 'upcoming', label: 'Upcoming' },
                { key: 'completed', label: 'Completed' },
                { key: 'cancelled', label: 'Cancelled / Rejected' },
              ] as const
            ).map((tab) => (
              <button
                key={tab.key}
                type="button"
                onClick={() => setBookingTab(tab.key)}
                className={`rounded-full px-3 py-1 text-xs font-medium transition ${
                  bookingTab === tab.key
                    ? 'bg-slate-900 text-white'
                    : 'border border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>

        {error && <p className="mt-3 text-sm text-rose-700">{error}</p>}

        {filteredBookings.length === 0 ? (
          <div className="mt-6 rounded-xl border border-dashed border-slate-200 bg-slate-50 p-8 text-center">
            <Calendar className="mx-auto h-7 w-7 text-slate-400" />
            <p className="mt-2 text-sm font-medium text-slate-700">
              No bookings in this view
            </p>
          </div>
        ) : (
          <ul className="mt-5 space-y-3">
            {filteredBookings.map((b) => (
              <li
                key={b.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 p-4"
              >
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="text-sm font-semibold text-slate-900">
                      {b.facility_name ?? 'Facility'}
                    </p>
                    <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-slate-700">
                      {b.booking_reference ?? b.id.slice(0, 8)}
                    </span>
                  </div>
                  <p className="text-xs text-slate-500">
                    {new Date(b.start_at).toUTCString()} →{' '}
                    {new Date(b.end_at).toISOString().slice(11, 16)} UTC ·{' '}
                    {b.participants_count} participant(s)
                    {b.purpose ? ` · ${b.purpose}` : ''}
                  </p>
                  {b.approval_note && (
                    <p className="mt-1 text-[11px] text-indigo-700">Note: {b.approval_note}</p>
                  )}
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <span
                    className={`rounded-full border px-2.5 py-0.5 text-xs font-medium capitalize ${BOOKING_STATUS_BADGE[b.status]}`}
                  >
                    {b.status.replace('_', ' ')}
                  </span>
                  {b.status === 'confirmed' && (
                    <button
                      type="button"
                      disabled={busyId === b.id}
                      onClick={() => void handleReminder(b.id)}
                      className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-xs font-medium text-indigo-700 hover:bg-indigo-100 disabled:opacity-50"
                    >
                      <Bell className="h-3.5 w-3.5" />
                      Reminder
                    </button>
                  )}
                  {(b.status === 'confirmed' || b.status === 'pending_approval') && (
                    <button
                      type="button"
                      disabled={busyId === b.id}
                      onClick={() => void handleCancel(b.id)}
                      className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-rose-50 px-2.5 py-1 text-xs font-medium text-rose-700 hover:bg-rose-100 disabled:opacity-50"
                    >
                      <XCircle className="h-3.5 w-3.5" />
                      Cancel
                    </button>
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
