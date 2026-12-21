import { useEffect, useState, type FormEvent } from 'react'
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  RefreshCw,
  Scale,
  ShoppingBasket,
  Store,
} from 'lucide-react'
import {
  adjustGroupOrderPrice,
  ApiClientError,
  compareVendors,
  decideGroupOrder,
  fetchDemandAggregation,
  fetchVendorQuotes,
  proposeGroupOrder,
  submitGroceryRequest,
  updateGroupOrderStatus,
} from '../lib/api'
import type {
  CurrentUser,
  DemandAggregation,
  GroceryRequest,
  GroupOrder,
  Vendor,
  VendorComparisonOption,
  VendorQuote,
} from '../types/nestly'

interface GroceryPanelProps {
  accessToken: string
  user: CurrentUser
  requests: GroceryRequest[]
  vendors: Vendor[]
  groupOrders: GroupOrder[]
  loading: boolean
  error: string | null
  onRefresh: () => void
}

export function GroceryPanel({
  accessToken,
  user,
  requests,
  vendors,
  groupOrders,
  loading,
  error,
  onRefresh,
}: GroceryPanelProps) {
  const defaultDate = new Date(Date.now() + 2 * 24 * 60 * 60 * 1000).toISOString().slice(0, 10)
  const [product, setProduct] = useState('')
  const [quantity, setQuantity] = useState('2')
  const [unit, setUnit] = useState('kg')
  const [requestedFor, setRequestedFor] = useState(defaultDate)
  const [submitting, setSubmitting] = useState(false)
  const [busyOrderId, setBusyOrderId] = useState<string | null>(null)
  const [selectedVendorId, setSelectedVendorId] = useState<string>(vendors[0]?.id ?? '')
  const [quotes, setQuotes] = useState<VendorQuote[]>([])
  const [aggregation, setAggregation] = useState<DemandAggregation | null>(null)
  const [comparisons, setComparisons] = useState<VendorComparisonOption[]>([])
  const [proposalProduct, setProposalProduct] = useState('Organic Tomatoes')
  const [proposalVendorId, setProposalVendorId] = useState<string>(vendors[0]?.id ?? '')
  const [feedback, setFeedback] = useState<{ type: 'ok' | 'err'; msg: string } | null>(null)

  const activeVendorId = selectedVendorId || vendors[0]?.id || ''
  const activeProposalVendorId = proposalVendorId || vendors[0]?.id || ''

  useEffect(() => {
    if (!activeVendorId) return
    void fetchVendorQuotes(accessToken, activeVendorId)
      .then(setQuotes)
      .catch(() => setQuotes([]))
  }, [accessToken, activeVendorId])

  useEffect(() => {
    void fetchDemandAggregation(accessToken)
      .then(setAggregation)
      .catch(() => setAggregation(null))
    void compareVendors(accessToken)
      .then(setComparisons)
      .catch(() => setComparisons([]))
  }, [accessToken, requests, groupOrders])

  async function handleSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    setFeedback(null)
    const qty = Number(quantity)
    if (!product.trim() || !Number.isFinite(qty) || qty <= 0) {
      setFeedback({ type: 'err', msg: 'Enter a valid product and positive quantity.' })
      return
    }
    setSubmitting(true)
    try {
      await submitGroceryRequest(accessToken, {
        product: product.trim(),
        quantity: qty,
        unit: unit.trim(),
        requested_for: requestedFor,
        apartment_id: user.apartments[0]?.id,
      })
      setProduct('')
      setFeedback({ type: 'ok', msg: 'Grocery request saved.' })
      onRefresh()
    } catch (err) {
      setFeedback({
        type: 'err',
        msg: err instanceof ApiClientError ? err.message : 'Failed to save grocery request.',
      })
    } finally {
      setSubmitting(false)
    }
  }

  async function handleOrderDecision(orderId: string, decision: 'approved' | 'rejected') {
    setFeedback(null)
    setBusyOrderId(orderId)
    try {
      await decideGroupOrder(accessToken, orderId, decision)
      setFeedback({ type: 'ok', msg: `Group order share marked ${decision}.` })
      onRefresh()
    } catch (err) {
      setFeedback({
        type: 'err',
        msg: err instanceof ApiClientError ? err.message : 'Failed to record order approval.',
      })
    } finally {
      setBusyOrderId(null)
    }
  }

  async function handleProposeOrder(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (!activeProposalVendorId || !proposalProduct.trim()) return
    setFeedback(null)
    setSubmitting(true)
    try {
      await proposeGroupOrder(accessToken, {
        vendor_id: activeProposalVendorId,
        product: proposalProduct.trim(),
      })
      setFeedback({
        type: 'ok',
        msg: 'Group order proposal published. Resident approvals are required before placement.',
      })
      onRefresh()
    } catch (err) {
      setFeedback({
        type: 'err',
        msg: err instanceof ApiClientError ? err.message : 'Failed to create proposal.',
      })
    } finally {
      setSubmitting(false)
    }
  }

  async function handleAdvanceStatus(orderId: string, nextStatus: string) {
    setFeedback(null)
    setBusyOrderId(orderId)
    try {
      await updateGroupOrderStatus(accessToken, orderId, nextStatus)
      setFeedback({ type: 'ok', msg: `Order status updated to '${nextStatus}'.` })
      onRefresh()
    } catch (err) {
      setFeedback({
        type: 'err',
        msg: err instanceof ApiClientError ? err.message : 'Could not update order status.',
      })
    } finally {
      setBusyOrderId(null)
    }
  }

  async function handleAdjustPrice(orderId: string, currentEstimate: number) {
    setFeedback(null)
    setBusyOrderId(orderId)
    try {
      const bumped = Number((currentEstimate + 1.5).toFixed(2))
      await adjustGroupOrderPrice(accessToken, orderId, bumped)
      setFeedback({
        type: 'ok',
        msg: `Price updated to $${bumped.toFixed(2)}. Previous participant approvals invalidated for re-approval.`,
      })
      onRefresh()
    } catch (err) {
      setFeedback({
        type: 'err',
        msg: err instanceof ApiClientError ? err.message : 'Failed to adjust price.',
      })
    } finally {
      setBusyOrderId(null)
    }
  }

  return (
    <div className="space-y-6">
      {user.role !== 'resident' && feedback && (
        <div
          className={`flex items-start gap-2 rounded-lg border p-3 text-sm ${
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

      {user.role === 'resident' && (
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-base font-semibold text-slate-900">Submit grocery request</h2>
          <p className="mt-1 text-xs text-slate-500">
            Requests feed into community group procurement proposals.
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

          <form onSubmit={handleSubmit} className="mt-4 grid gap-4 sm:grid-cols-4">
            <div className="sm:col-span-2">
              <label className="block text-xs font-medium text-slate-700">Item</label>
              <input
                type="text"
                required
                minLength={2}
                value={product}
                onChange={(e) => setProduct(e.target.value)}
                placeholder="Organic Tomatoes"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700">Quantity &amp; unit</label>
              <div className="mt-1 flex gap-2">
                <input
                  type="number"
                  step="0.5"
                  min="0.1"
                  required
                  value={quantity}
                  onChange={(e) => setQuantity(e.target.value)}
                  className="w-20 rounded-lg border border-slate-300 px-2.5 py-2 text-sm"
                />
                <select
                  value={unit}
                  onChange={(e) => setUnit(e.target.value)}
                  className="flex-1 rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-sm"
                >
                  <option value="kg">kg</option>
                  <option value="g">g</option>
                  <option value="liter">liter</option>
                  <option value="ml">ml</option>
                  <option value="pack">pack</option>
                  <option value="dozen">dozen</option>
                </select>
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700">Preferred date</label>
              <input
                type="date"
                required
                value={requestedFor}
                onChange={(e) => setRequestedFor(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div className="flex justify-end sm:col-span-4">
              <button
                type="submit"
                disabled={submitting || user.apartments.length === 0}
                className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
              >
                {submitting ? 'Saving...' : 'Add grocery request'}
              </button>
            </div>
          </form>
        </section>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-900">Grocery demand list</h2>
            <button
              type="button"
              onClick={onRefresh}
              disabled={loading}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
              Refresh
            </button>
          </div>
          {error && <p className="mt-3 text-sm text-rose-700">{error}</p>}
          {requests.length === 0 ? (
            <div className="mt-5 rounded-xl border border-dashed border-slate-200 bg-slate-50 p-6 text-center">
              <ShoppingBasket className="mx-auto h-6 w-6 text-slate-400" />
              <p className="mt-2 text-xs text-slate-500">No grocery requests submitted yet.</p>
            </div>
          ) : (
            <ul className="mt-4 space-y-2.5">
              {requests.map((r) => (
                <li key={r.id} className="flex items-center justify-between rounded-xl border border-slate-200 p-3">
                  <div>
                    <p className="text-sm font-medium text-slate-900">
                      {r.product} ({r.quantity} {r.unit})
                    </p>
                    <p className="text-xs text-slate-500">
                      {r.apartment_label ?? 'Unit'} · For {r.requested_for}
                    </p>
                  </div>
                  <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium capitalize text-slate-700">
                    {r.status}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-base font-semibold text-slate-900">Vendor quotes</h2>
              <p className="text-xs text-slate-500">Simulated/demo quotes are explicitly labeled.</p>
            </div>
            <Store className="h-4 w-4 text-slate-400" />
          </div>

          {vendors.length === 0 ? (
            <p className="mt-5 text-xs text-slate-500">No active vendors seeded yet.</p>
          ) : (
            <>
              <select
                value={activeVendorId}
                onChange={(e) => setSelectedVendorId(e.target.value)}
                className="mt-3 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                {vendors.map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.name} — {v.location_area}
                  </option>
                ))}
              </select>

              <ul className="mt-4 space-y-2">
                {quotes.map((q) => (
                  <li key={q.id} className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50 px-3 py-2 text-xs">
                    <div>
                      <span className="font-medium text-slate-800">{q.product}</span>
                      <span className="ml-2 text-slate-500">per {q.unit}</span>
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-slate-900">${q.price.toFixed(2)}</span>
                      <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-amber-800">
                        {q.source_type}
                      </span>
                    </div>
                  </li>
                ))}
              </ul>
            </>
          )}
        </section>
      </div>

      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <Scale className="h-4 w-4 text-indigo-600" />
              Unit-Normalized Community Demand &amp; Vendor Comparison
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">
              Compatible units (g→kg, ml→liter) are aggregated; incompatible units trigger mismatch alerts.
            </p>
          </div>
          <span className="rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-[11px] font-semibold uppercase text-amber-800">
            Simulated Demo Vendor Quotes
          </span>
        </div>

        {aggregation && aggregation.unit_mismatches.length > 0 && (
          <div className="mt-3 space-y-1 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
            {aggregation.unit_mismatches.map((warn) => (
              <p key={warn} className="flex items-center gap-1.5 font-medium">
                <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                {warn}
              </p>
            ))}
          </div>
        )}

        <div className="mt-4 grid gap-4 lg:grid-cols-2">
          <div className="rounded-xl border border-slate-200 p-4">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Aggregated Open Demand
            </h3>
            {!aggregation || aggregation.items.length === 0 ? (
              <p className="mt-2 text-xs text-slate-500">No open grocery demand yet.</p>
            ) : (
              <ul className="mt-3 space-y-2">
                {aggregation.items.map((item) => (
                  <li
                    key={`${item.product}-${item.normalized_unit}-${item.requested_for}`}
                    className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2 text-xs"
                  >
                    <div>
                      <span className="font-medium text-slate-900">{item.product}</span>
                      <span className="ml-2 text-slate-500">for {item.requested_for}</span>
                    </div>
                    <span className="font-semibold text-slate-800">
                      {item.total_quantity} {item.normalized_unit} ({item.request_count} reqs)
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="rounded-xl border border-slate-200 p-4">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Cross-Vendor Price Comparison
            </h3>
            {comparisons.length === 0 ? (
              <p className="mt-2 text-xs text-slate-500">No vendor quotes seeded.</p>
            ) : (
              <ul className="mt-3 space-y-2">
                {comparisons.slice(0, 6).map((opt) => (
                  <li
                    key={`${opt.vendor_id}-${opt.product}-${opt.unit}`}
                    className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2 text-xs"
                  >
                    <div>
                      <span className="font-medium text-slate-900">{opt.product}</span>
                      <span className="ml-2 text-slate-500">{opt.vendor_name}</span>
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-slate-900">
                        ${opt.unit_price.toFixed(2)}/{opt.unit}
                      </span>
                      <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-amber-800">
                        {opt.source_type}
                      </span>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>

        {user.role === 'admin' && vendors.length > 0 && (
          <form onSubmit={handleProposeOrder} className="mt-4 flex flex-wrap items-end gap-3 border-t border-slate-100 pt-4">
            <div>
              <label className="block text-xs font-medium text-slate-700">Vendor</label>
              <select
                value={activeProposalVendorId}
                onChange={(e) => setProposalVendorId(e.target.value)}
                className="mt-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs"
              >
                {vendors.map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">Product</label>
              <input
                type="text"
                required
                value={proposalProduct}
                onChange={(e) => setProposalProduct(e.target.value)}
                className="mt-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
              />
            </div>
            <button
              type="submit"
              disabled={submitting}
              className="rounded-lg bg-slate-900 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
            >
              {submitting ? 'Publishing...' : 'Publish group proposal'}
            </button>
          </form>
        )}
      </section>

      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="text-base font-semibold text-slate-900">Group order proposals</h2>
        <p className="mt-0.5 text-xs text-slate-500">
          Explicit resident approval is required before any order share is committed.
        </p>

        {groupOrders.length === 0 ? (
          <p className="mt-4 text-xs text-slate-500">No group order proposals available.</p>
        ) : (
          <div className="mt-4 space-y-4">
            {groupOrders.map((order) => {
              const myShare = order.participants.find((p) => p.resident_id === user.id)
              return (
                <div key={order.id} className="rounded-xl border border-slate-200 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <p className="text-sm font-semibold text-slate-900">
                        {order.vendor_name ?? 'Vendor'} · Est. ${order.total_estimate.toFixed(2)}
                      </p>
                      <p className="text-xs text-slate-500">
                        Approval: <strong className="capitalize">{order.approval_status}</strong> · Order:{' '}
                        <strong className="capitalize">{order.order_status}</strong>
                      </p>
                    </div>
                    <span className="rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-xs font-medium uppercase text-amber-800">
                      {order.source_type} quote
                    </span>
                  </div>

                  {user.role === 'admin' && (
                    <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-3 text-xs">
                      <button
                        type="button"
                        disabled={busyOrderId === order.id}
                        onClick={() => void handleAdvanceStatus(order.id, 'placed')}
                        className="rounded-lg bg-slate-900 px-2.5 py-1 font-medium text-white hover:bg-slate-800 disabled:opacity-50"
                      >
                        Place Order
                      </button>
                      <button
                        type="button"
                        disabled={busyOrderId === order.id}
                        onClick={() => void handleAdvanceStatus(order.id, 'delivered')}
                        className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                      >
                        Mark Delivered
                      </button>
                      <button
                        type="button"
                        disabled={busyOrderId === order.id}
                        onClick={() => void handleAdjustPrice(order.id, order.total_estimate)}
                        className="rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1 font-medium text-amber-800 hover:bg-amber-100 disabled:opacity-50"
                      >
                        Adjust Price (+$1.50 · Invalidates Approvals)
                      </button>
                    </div>
                  )}

                  {myShare && (
                    <div className="mt-3 flex flex-wrap items-center justify-between gap-3 rounded-lg bg-slate-50 p-3 text-xs">
                      <div>
                        Your share: <strong>{myShare.quantity_share}</strong> ($
                        {myShare.amount_share.toFixed(2)}) · Status:{' '}
                        <strong className="capitalize">{myShare.approval_status}</strong>
                      </div>
                      {user.role === 'resident' && myShare.approval_status === 'pending' && (
                        <div className="flex gap-2">
                          <button
                            type="button"
                            disabled={busyOrderId === order.id}
                            onClick={() => void handleOrderDecision(order.id, 'approved')}
                            className="rounded-lg bg-emerald-600 px-3 py-1 font-medium text-white hover:bg-emerald-700"
                          >
                            Approve my share
                          </button>
                          <button
                            type="button"
                            disabled={busyOrderId === order.id}
                            onClick={() => void handleOrderDecision(order.id, 'rejected')}
                            className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-1 font-medium text-rose-700"
                          >
                            Decline
                          </button>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        )}
      </section>
    </div>
  )
}
