import { useEffect, useState, type FormEvent } from 'react'
import { AlertCircle, Bell, Calendar, CheckCircle2, RefreshCw, XCircle } from 'lucide-react'
import {
  ApiClientError,
  cancelBooking,
  createBooking,
  fetchFacilityAvailability,
  sendBookingReminder,
} from '../lib/api'
import type { Booking, CurrentUser, Facility, FacilityAvailability } from '../types/nestly'

interface FacilitiesPanelProps {
  accessToken: string
  user: CurrentUser
  facilities: Facility[]
  bookings: Booking[]
  loading: boolean
  error: string | null
  onRefresh: () => void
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
  const tomorrowDate = new Date(Date.now() + 24 * 60 * 60 * 1000).toISOString().slice(0, 10)
  const [facilityId, setFacilityId] = useState(facilities[0]?.id ?? '')
  const [targetDate, setTargetDate] = useState(tomorrowDate)
  const [startHour, setStartHour] = useState('14:00')
  const [endHour, setEndHour] = useState('15:00')
  const [purpose, setPurpose] = useState('')
  const [availability, setAvailability] = useState<FacilityAvailability | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [cancellingId, setCancellingId] = useState<string | null>(null)
  const [feedback, setFeedback] = useState<{ type: 'ok' | 'err'; msg: string } | null>(null)

  const selectedFacilityId = facilityId || facilities[0]?.id || ''

  useEffect(() => {
    if (!selectedFacilityId || !targetDate) return
    void fetchFacilityAvailability(accessToken, selectedFacilityId, targetDate)
      .then(setAvailability)
      .catch(() => setAvailability(null))
  }, [accessToken, selectedFacilityId, targetDate, bookings])

  async function handleBook(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    setFeedback(null)
    if (!selectedFacilityId) return
    setSubmitting(true)
    try {
      await createBooking(accessToken, {
        facility_id: selectedFacilityId,
        start_at: `${targetDate}T${startHour}:00Z`,
        end_at: `${targetDate}T${endHour}:00Z`,
        purpose: purpose.trim() || undefined,
      })
      setPurpose('')
      setFeedback({ type: 'ok', msg: 'Facility booked (conflict-checked in backend).' })
      onRefresh()
    } catch (err) {
      setFeedback({
        type: 'err',
        msg: err instanceof ApiClientError ? err.message : 'Failed to create booking.',
      })
    } finally {
      setSubmitting(false)
    }
  }

  async function handleCancel(bookingId: string) {
    setFeedback(null)
    setCancellingId(bookingId)
    try {
      await cancelBooking(accessToken, bookingId)
      setFeedback({ type: 'ok', msg: 'Booking cancelled.' })
      onRefresh()
    } catch (err) {
      setFeedback({
        type: 'err',
        msg: err instanceof ApiClientError ? err.message : 'Failed to cancel booking.',
      })
    } finally {
      setCancellingId(null)
    }
  }

  async function handleReminder(bookingId: string) {
    setFeedback(null)
    setCancellingId(bookingId)
    try {
      const res = await sendBookingReminder(accessToken, bookingId)
      setFeedback({
        type: 'ok',
        msg: `Booking reminder recorded via ${res.channel} (simulated email sink).`,
      })
      onRefresh()
    } catch (err) {
      setFeedback({
        type: 'err',
        msg: err instanceof ApiClientError ? err.message : 'Failed to send booking reminder.',
      })
    } finally {
      setCancellingId(null)
    }
  }

  return (
    <div className="space-y-6">
      {user.role === 'resident' && (
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-base font-semibold text-slate-900">Book a community facility</h2>
          <p className="mt-1 text-xs text-slate-500">
            Times are checked in UTC against facility hours, max duration, and overlapping bookings.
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

          {facilities.length === 0 ? (
            <p className="mt-4 text-xs text-slate-500">
              No active facilities seeded yet. Run <code className="rounded bg-slate-100 px-1">seed_week2.py</code>.
            </p>
          ) : (
            <form onSubmit={handleBook} className="mt-4 grid gap-4 sm:grid-cols-4">
              <div className="sm:col-span-2">
                <label className="block text-xs font-medium text-slate-700">Facility</label>
                <select
                  value={selectedFacilityId}
                  onChange={(e) => setFacilityId(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                >
                  {facilities.map((f) => (
                    <option key={f.id} value={f.id}>
                      {f.name} (cap {f.capacity}, max {f.booking_duration_minutes}m)
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700">Date (UTC)</label>
                <input
                  type="date"
                  required
                  value={targetDate}
                  onChange={(e) => setTargetDate(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>

              <div className="flex gap-2">
                <div className="flex-1">
                  <label className="block text-xs font-medium text-slate-700">Start</label>
                  <input
                    type="time"
                    required
                    value={startHour}
                    onChange={(e) => setStartHour(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-2 py-2 text-sm"
                  />
                </div>
                <div className="flex-1">
                  <label className="block text-xs font-medium text-slate-700">End</label>
                  <input
                    type="time"
                    required
                    value={endHour}
                    onChange={(e) => setEndHour(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-2 py-2 text-sm"
                  />
                </div>
              </div>

              <div className="sm:col-span-3">
                <label className="block text-xs font-medium text-slate-700">Purpose (optional)</label>
                <input
                  type="text"
                  value={purpose}
                  onChange={(e) => setPurpose(e.target.value)}
                  placeholder="Study session / family gathering"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>

              <div className="flex items-end justify-end">
                <button
                  type="submit"
                  disabled={submitting}
                  className="w-full rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
                >
                  {submitting ? 'Booking...' : 'Reserve slot'}
                </button>
              </div>
            </form>
          )}

          {availability && (
            <div className="mt-4 rounded-xl bg-slate-50 p-3 text-xs text-slate-600">
              <span className="font-medium text-slate-800">
                {availability.facility.name} ({availability.facility.opening_hours.open ?? '06:00'}–
                {availability.facility.opening_hours.close ?? '22:00'} UTC)
              </span>{' '}
              · Reserved on {availability.date}:{' '}
              {availability.confirmed_bookings.length === 0
                ? 'None'
                : availability.confirmed_bookings
                    .map(
                      (b) =>
                        `${new Date(b.start_at).toISOString().slice(11, 16)}-${new Date(b.end_at).toISOString().slice(11, 16)}`,
                    )
                    .join(', ')}
            </div>
          )}
        </section>
      )}

      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              {user.role === 'admin' ? 'All facility bookings' : 'Your facility bookings'}
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">Double bookings are blocked by Postgres exclusion constraints.</p>
          </div>
          <button
            type="button"
            onClick={onRefresh}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>

        {error && <p className="mt-3 text-sm text-rose-700">{error}</p>}

        {bookings.length === 0 ? (
          <div className="mt-6 rounded-xl border border-dashed border-slate-200 bg-slate-50 p-8 text-center">
            <Calendar className="mx-auto h-7 w-7 text-slate-400" />
            <p className="mt-2 text-sm font-medium text-slate-700">No bookings recorded yet</p>
          </div>
        ) : (
          <ul className="mt-5 space-y-3">
            {bookings.map((b) => (
              <li key={b.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 p-4">
                <div>
                  <p className="text-sm font-semibold text-slate-900">{b.facility_name ?? 'Facility'}</p>
                  <p className="text-xs text-slate-500">
                    {new Date(b.start_at).toUTCString()} → {new Date(b.end_at).toISOString().slice(11, 16)} UTC
                    {b.purpose ? ` · ${b.purpose}` : ''}
                  </p>
                </div>

                <div className="flex items-center gap-2">
                  <span
                    className={`rounded-full border px-2.5 py-0.5 text-xs font-medium capitalize ${
                      b.status === 'confirmed'
                        ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
                        : 'border-slate-200 bg-slate-100 text-slate-600'
                    }`}
                  >
                    {b.status}
                  </span>
                  {b.status === 'confirmed' && (
                    <>
                      <button
                        type="button"
                        disabled={cancellingId === b.id}
                        onClick={() => void handleReminder(b.id)}
                        className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-xs font-medium text-indigo-700 hover:bg-indigo-100 disabled:opacity-50"
                      >
                        <Bell className="h-3.5 w-3.5" />
                        Reminder
                      </button>
                      <button
                        type="button"
                        disabled={cancellingId === b.id}
                        onClick={() => void handleCancel(b.id)}
                        className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-rose-50 px-2.5 py-1 text-xs font-medium text-rose-700 hover:bg-rose-100 disabled:opacity-50"
                      >
                        <XCircle className="h-3.5 w-3.5" />
                        Cancel
                      </button>
                    </>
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
