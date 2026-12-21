import { useState } from 'react'
import {
  Activity,
  Calendar,
  DoorOpen,
  Package,
  RefreshCw,
  ShoppingBasket,
  Wrench,
} from 'lucide-react'
import type {
  Booking,
  GroceryRequest,
  GroupCampaign,
  GroupOrder,
  MarketplaceOrder,
  ResidentActivityItem,
} from '../types/nestly'

interface ResidentActivityPanelProps {
  activity: ResidentActivityItem[]
  bookings: Booking[]
  groceryRequests: GroceryRequest[]
  groupOrders: GroupOrder[]
  marketplaceOrders?: MarketplaceOrder[]
  groupCampaigns?: GroupCampaign[]
  loading: boolean
  error: string | null
  onRefresh: () => void
}

const TYPE_ICON: Record<string, typeof Activity> = {
  maintenance: Wrench,
  booking: Calendar,
  grocery_request: ShoppingBasket,
  grocery_order: ShoppingBasket,
  group_order: ShoppingBasket,
  group_campaign: ShoppingBasket,
  visitor: DoorOpen,
  delivery: Package,
}

export function ResidentActivityPanel({
  activity,
  bookings,
  groceryRequests,
  groupOrders,
  marketplaceOrders = [],
  groupCampaigns = [],
  loading,
  error,
  onRefresh,
}: ResidentActivityPanelProps) {
  const [filter, setFilter] = useState<'all' | 'maintenance' | 'booking' | 'grocery' | 'visitor'>(
    'all',
  )

  const filtered = activity.filter((item) => {
    if (filter === 'all') return true
    if (filter === 'grocery') {
      return (
        item.activity_type === 'grocery_request' ||
        item.activity_type === 'grocery_order' ||
        item.activity_type === 'group_order' ||
        item.activity_type === 'group_campaign'
      )
    }
    if (filter === 'visitor') {
      return item.activity_type === 'visitor' || item.activity_type === 'delivery'
    }
    return item.activity_type === filter
  })

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <Activity className="h-4 w-4 text-indigo-600" />
              Resident Activity &amp; Service History
            </h1>
            <p className="mt-0.5 text-xs text-slate-500">
              Chronological audit of your maintenance tickets, facility reservations, grocery
              orders, and visitor passes.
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

        <div className="mt-4 flex flex-wrap gap-1.5">
          {(
            [
              { key: 'all', label: 'All Activity' },
              { key: 'maintenance', label: 'Maintenance' },
              { key: 'booking', label: 'Bookings' },
              { key: 'grocery', label: 'Grocery & Orders' },
              { key: 'visitor', label: 'Visitors' },
            ] as const
          ).map((chip) => (
            <button
              key={chip.key}
              type="button"
              onClick={() => setFilter(chip.key)}
              className={`rounded-full px-3 py-1 text-xs font-medium transition ${
                filter === chip.key
                  ? 'bg-slate-900 text-white'
                  : 'border border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
              }`}
            >
              {chip.label}
            </button>
          ))}
        </div>

        {error && (
          <div className="mt-4 rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700">
            {error}
          </div>
        )}

        {loading && activity.length === 0 ? (
          <div className="mt-5 space-y-2.5">
            <div className="h-16 animate-pulse rounded-xl bg-slate-100" />
            <div className="h-16 animate-pulse rounded-xl bg-slate-100" />
          </div>
        ) : filtered.length === 0 ? (
          <div className="mt-5 rounded-xl border border-dashed border-slate-200 bg-slate-50 p-8 text-center text-xs text-slate-500">
            No resident activity recorded for this category yet.
          </div>
        ) : (
          <ul className="mt-5 space-y-2.5">
            {filtered.map((item) => {
              const Icon = TYPE_ICON[item.activity_type] ?? Activity
              return (
                <li
                  key={item.id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 p-3.5"
                >
                  <div className="flex items-start gap-3">
                    <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-slate-100 text-slate-700">
                      <Icon className="h-4 w-4" />
                    </div>
                    <div>
                      <p className="text-sm font-semibold text-slate-900">{item.title}</p>
                      <p className="text-xs text-slate-600">{item.description}</p>
                      <p className="mt-1 text-[11px] text-slate-400">
                        {new Date(item.timestamp).toLocaleString()}
                      </p>
                    </div>
                  </div>
                  <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium capitalize text-slate-700">
                    {item.status.replace('_', ' ')}
                  </span>
                </li>
              )
            })}
          </ul>
        )}
      </section>

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
            <Calendar className="h-4 w-4 text-sky-600" />
            Booking History
          </h2>
          {bookings.length === 0 ? (
            <p className="mt-4 text-xs text-slate-500">No facility bookings yet.</p>
          ) : (
            <ul className="mt-4 space-y-2">
              {bookings.map((b) => (
                <li
                  key={b.id}
                  className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50 px-3.5 py-2.5 text-xs"
                >
                  <div>
                    <p className="font-semibold text-slate-900">{b.facility_name ?? 'Facility'}</p>
                    <p className="text-slate-500">
                      {new Date(b.start_at).toLocaleDateString()} ·{' '}
                      {new Date(b.start_at).toLocaleTimeString([], {
                        hour: '2-digit',
                        minute: '2-digit',
                      })}
                    </p>
                  </div>
                  <span className="rounded-full bg-white px-2.5 py-0.5 font-medium capitalize text-slate-700 shadow-xs">
                    {b.status}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
            <ShoppingBasket className="h-4 w-4 text-emerald-600" />
            Grocery &amp; Group Order History
          </h2>
          {groceryRequests.length === 0 &&
          groupOrders.length === 0 &&
          marketplaceOrders.length === 0 &&
          groupCampaigns.length === 0 ? (
            <p className="mt-4 text-xs text-slate-500">No grocery requests or group orders yet.</p>
          ) : (
            <ul className="mt-4 space-y-2">
              {marketplaceOrders.map((mo) => (
                <li
                  key={mo.id}
                  className="flex items-center justify-between rounded-xl border border-emerald-100 bg-emerald-50/50 px-3.5 py-2.5 text-xs"
                >
                  <div>
                    <p className="font-semibold text-slate-900">
                      {mo.order_reference} (${mo.total_price.toFixed(2)})
                    </p>
                    <p className="text-slate-500">
                      {mo.items.length} item(s) · {mo.fulfillment_type}
                    </p>
                  </div>
                  <span className="rounded-full bg-white px-2.5 py-0.5 font-medium capitalize text-slate-700 shadow-xs">
                    {mo.status.replace(/_/g, ' ')}
                  </span>
                </li>
              ))}
              {groupCampaigns.map((camp) => (
                <li
                  key={camp.id}
                  className="flex items-center justify-between rounded-xl border border-indigo-100 bg-indigo-50/40 px-3.5 py-2.5 text-xs"
                >
                  <div>
                    <p className="font-semibold text-slate-900">
                      {camp.campaign_reference} · {camp.product_name ?? camp.title}
                    </p>
                    <p className="text-slate-500">
                      {camp.current_quantity}/{camp.target_quantity} {camp.unit} @ $
                      {camp.bulk_unit_price.toFixed(2)}
                    </p>
                  </div>
                  <span className="rounded-full bg-white px-2.5 py-0.5 font-medium capitalize text-slate-700 shadow-xs">
                    {camp.status.replace(/_/g, ' ')}
                  </span>
                </li>
              ))}
              {groupOrders.map((o) => (
                <li
                  key={o.id}
                  className="flex items-center justify-between rounded-xl border border-indigo-100 bg-indigo-50/40 px-3.5 py-2.5 text-xs"
                >
                  <div>
                    <p className="font-semibold text-slate-900">
                      {o.vendor_name ?? 'Group Order'} (${o.total_estimate.toFixed(2)})
                    </p>
                    <p className="text-slate-500">
                      Approval: {o.approval_status} · {o.source_type.toUpperCase()}
                    </p>
                  </div>
                  <span className="rounded-full bg-white px-2.5 py-0.5 font-medium capitalize text-slate-700 shadow-xs">
                    {o.order_status}
                  </span>
                </li>
              ))}
              {groceryRequests.map((g) => (
                <li
                  key={g.id}
                  className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50 px-3.5 py-2.5 text-xs"
                >
                  <div>
                    <p className="font-semibold text-slate-900">
                      {g.product} ({g.quantity} {g.unit})
                    </p>
                    <p className="text-slate-500">Requested for {g.requested_for}</p>
                  </div>
                  <span className="rounded-full bg-white px-2.5 py-0.5 font-medium capitalize text-slate-700 shadow-xs">
                    {g.status}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </div>
  )
}
