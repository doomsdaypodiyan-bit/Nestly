import { useState, type FormEvent } from 'react'
import { AlertCircle, CheckCircle2, Package, RefreshCw, Truck } from 'lucide-react'
import { ApiClientError, createDelivery, updateDeliveryStatus } from '../lib/api'
import type {
  ApartmentRecord,
  CurrentUser,
  DeliveryRecord,
  DeliveryStatus,
  DeliveryType,
} from '../types/nestly'

interface SecurityDeliveriesPanelProps {
  accessToken: string
  user: CurrentUser
  apartments: ApartmentRecord[]
  deliveries: DeliveryRecord[]
  loading: boolean
  onRefresh: () => void
}

const DELIVERY_TYPES: { value: DeliveryType; label: string }[] = [
  { value: 'food', label: 'Food' },
  { value: 'grocery', label: 'Grocery' },
  { value: 'courier', label: 'Courier / Parcel' },
  { value: 'medicine', label: 'Medicine' },
  { value: 'other', label: 'Other' },
]

const STATUS_BADGE: Record<DeliveryStatus, string> = {
  at_gate: 'bg-amber-50 text-amber-800 border-amber-200',
  notified: 'bg-indigo-50 text-indigo-700 border-indigo-200',
  collected: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  returned: 'bg-slate-100 text-slate-600 border-slate-200',
}

export function SecurityDeliveriesPanel({
  accessToken,
  user,
  apartments,
  deliveries,
  loading,
  onRefresh,
}: SecurityDeliveriesPanelProps) {
  const [apartmentId, setApartmentId] = useState(apartments[0]?.id ?? '')
  const [residentName, setResidentName] = useState('')
  const [deliveryType, setDeliveryType] = useState<DeliveryType>('courier')
  const [vendor, setVendor] = useState('')
  const [courierName, setCourierName] = useState('')
  const [courierMobile, setCourierMobile] = useState('')
  const [trackingRef, setTrackingRef] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [busyId, setBusyId] = useState<string | null>(null)
  const [feedback, setFeedback] = useState<{ type: 'ok' | 'err'; msg: string } | null>(null)

  const selectedApt = apartmentId || apartments[0]?.id || ''
  const isStaff = user.role === 'security' || user.role === 'admin'

  async function handleRecordDelivery(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    setFeedback(null)
    if (!selectedApt) {
      setFeedback({ type: 'err', msg: 'Select a destination apartment.' })
      return
    }
    setSubmitting(true)
    try {
      await createDelivery(accessToken, {
        apartment_id: selectedApt,
        resident_name: residentName.trim() || undefined,
        delivery_type: deliveryType,
        vendor_or_carrier: vendor.trim(),
        courier_name: courierName.trim(),
        courier_mobile: courierMobile.trim() || undefined,
        tracking_reference: trackingRef.trim() || undefined,
      })
      setResidentName('')
      setVendor('')
      setCourierName('')
      setCourierMobile('')
      setTrackingRef('')
      setFeedback({ type: 'ok', msg: 'Delivery recorded and unit residents notified.' })
      onRefresh()
    } catch (err) {
      setFeedback({
        type: 'err',
        msg: err instanceof ApiClientError ? err.message : 'Failed to log delivery.',
      })
    } finally {
      setSubmitting(false)
    }
  }

  async function handleUpdateStatus(id: string, status: DeliveryStatus) {
    setFeedback(null)
    setBusyId(id)
    try {
      await updateDeliveryStatus(accessToken, id, status)
      setFeedback({ type: 'ok', msg: `Delivery marked '${status}'.` })
      onRefresh()
    } catch (err) {
      setFeedback({
        type: 'err',
        msg: err instanceof ApiClientError ? err.message : 'Failed to update delivery status.',
      })
    } finally {
      setBusyId(null)
    }
  }

  return (
    <div className="space-y-6">
      {isStaff && (
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
            <Truck className="h-4 w-4 text-amber-600" />
            Record Incoming Delivery
          </h2>
          <p className="mt-0.5 text-xs text-slate-500">
            Log food, grocery, courier, or medicine deliveries and notify the resident automatically.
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

          <form onSubmit={handleRecordDelivery} className="mt-4 grid gap-4 sm:grid-cols-3">
            <div>
              <label className="block text-xs font-medium text-slate-700">Apartment</label>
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
              <label className="block text-xs font-medium text-slate-700">Delivery Category</label>
              <select
                value={deliveryType}
                onChange={(e) => setDeliveryType(e.target.value as DeliveryType)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                {DELIVERY_TYPES.map((t) => (
                  <option key={t.value} value={t.value}>
                    {t.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700">Resident Name (optional)</label>
              <input
                type="text"
                value={residentName}
                onChange={(e) => setResidentName(e.target.value)}
                placeholder="Aarav Mehta"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700">Vendor / Carrier</label>
              <input
                type="text"
                required
                minLength={2}
                value={vendor}
                onChange={(e) => setVendor(e.target.value)}
                placeholder="BlueDart / GreenBasket / MedPlus"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700">Delivery Executive Name</label>
              <input
                type="text"
                required
                minLength={2}
                value={courierName}
                onChange={(e) => setCourierName(e.target.value)}
                placeholder="Vikram Singh"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700">Courier Mobile / Tracking</label>
              <div className="mt-1 flex gap-2">
                <input
                  type="text"
                  value={courierMobile}
                  onChange={(e) => setCourierMobile(e.target.value)}
                  placeholder="Phone"
                  className="w-1/2 rounded-lg border border-slate-300 px-2.5 py-2 text-xs"
                />
                <input
                  type="text"
                  value={trackingRef}
                  onChange={(e) => setTrackingRef(e.target.value)}
                  placeholder="Ref ID"
                  className="w-1/2 rounded-lg border border-slate-300 px-2.5 py-2 text-xs"
                />
              </div>
            </div>

            <div className="flex justify-end sm:col-span-3">
              <button
                type="submit"
                disabled={submitting || apartments.length === 0}
                className="rounded-xl bg-slate-900 px-5 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
              >
                {submitting ? 'Logging...' : 'Log delivery & notify resident'}
              </button>
            </div>
          </form>
        </section>
      )}

      {!isStaff && feedback && (
        <div
          className={`flex items-start gap-2 rounded-xl border p-3 text-xs ${
            feedback.type === 'ok'
              ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
              : 'border-rose-200 bg-rose-50 text-rose-700'
          }`}
        >
          <span>{feedback.msg}</span>
        </div>
      )}

      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <Package className="h-4 w-4 text-slate-700" />
              {isStaff ? 'All Gate Deliveries' : 'Deliveries for Your Apartment'}
            </h2>
            <p className="text-xs text-slate-500">
              Track parcel arrival, resident notifications, and collection confirmation.
            </p>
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

        {deliveries.length === 0 ? (
          <div className="mt-5 rounded-xl border border-dashed border-slate-200 bg-slate-50 p-8 text-center text-xs text-slate-500">
            No deliveries recorded yet.
          </div>
        ) : (
          <ul className="mt-4 space-y-3">
            {deliveries.map((d) => (
              <li
                key={d.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 p-4"
              >
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-semibold uppercase text-slate-700">
                      {d.delivery_type}
                    </span>
                    <span className="text-sm font-semibold text-slate-900">
                      {d.vendor_or_carrier}
                    </span>
                    <span className="text-xs text-slate-500">
                      {d.apartment_label ?? 'Unit'}
                      {d.resident_name ? ` (${d.resident_name})` : ''}
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-slate-600">
                    Courier: {d.courier_name}
                    {d.courier_mobile ? ` · ${d.courier_mobile}` : ''}
                    {d.tracking_reference ? ` · Ref: ${d.tracking_reference}` : ''}
                  </p>
                  <p className="mt-0.5 text-[11px] text-slate-400">
                    Received: {new Date(d.received_at).toLocaleString()}
                    {d.collected_at
                      ? ` · Collected: ${new Date(d.collected_at).toLocaleString()}`
                      : ''}
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <span
                    className={`rounded-full border px-2.5 py-0.5 text-xs font-medium capitalize ${STATUS_BADGE[d.status]}`}
                  >
                    {d.status.replace('_', ' ')}
                  </span>
                  {(d.status === 'at_gate' || d.status === 'notified') && (
                    <button
                      type="button"
                      disabled={busyId === d.id}
                      onClick={() => void handleUpdateStatus(d.id, 'collected')}
                      className="rounded-lg bg-emerald-600 px-3 py-1 text-xs font-medium text-white hover:bg-emerald-700 disabled:opacity-50"
                    >
                      Mark Collected
                    </button>
                  )}
                  {isStaff && d.status !== 'collected' && d.status !== 'returned' && (
                    <button
                      type="button"
                      disabled={busyId === d.id}
                      onClick={() => void handleUpdateStatus(d.id, 'returned')}
                      className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50"
                    >
                      Returned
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
