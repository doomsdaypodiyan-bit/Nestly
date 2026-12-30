import { useState, type FormEvent } from 'react'
import {
  ArrowRight,
  Bell,
  Bot,
  Calendar,
  ClipboardList,
  Megaphone,
  Pin,
  RefreshCw,
  Send,
  Users,
  Wrench,
} from 'lucide-react'
import { ApiClientError, executeAgent } from '../lib/api'
import type { AgentExecuteResponse, CurrentUser, ResidentDashboardSummary } from '../types/nestly'
import { LinkApartmentCard } from './LinkApartmentCard'

interface ResidentDashboardPanelProps {
  accessToken: string
  user: CurrentUser
  dashboard: ResidentDashboardSummary | null
  loading: boolean
  error: string | null
  onRefresh: () => void
  onNavigate: (tab: string) => void
  onUserUpdated?: (updated: CurrentUser) => void
}

const STATUS_BAR_COLORS: Record<string, string> = {
  Pending: 'bg-sky-500',
  Assigned: 'bg-amber-500',
  'In Progress': 'bg-orange-500',
  Completed: 'bg-emerald-500',
}

export function ResidentDashboardPanel({
  accessToken,
  user,
  dashboard,
  loading,
  error,
  onRefresh,
  onNavigate,
  onUserUpdated,
}: ResidentDashboardPanelProps) {
  const [aiInput, setAiInput] = useState('')
  const [aiBusy, setAiBusy] = useState(false)
  const [aiReply, setAiReply] = useState<AgentExecuteResponse | null>(null)
  const [aiErr, setAiErr] = useState<string | null>(null)

  async function handleQuickAsk(e: FormEvent) {
    e.preventDefault()
    if (!aiInput.trim()) return
    setAiBusy(true)
    setAiErr(null)
    try {
      const res = await executeAgent(accessToken, aiInput.trim())
      setAiReply(res)
      onRefresh()
    } catch (err) {
      setAiErr(err instanceof ApiClientError ? err.message : 'AI assistant error.')
    } finally {
      setAiBusy(false)
    }
  }
  const primaryApt = user.apartments[0]
  const totalComplaints =
    dashboard?.complaint_status_breakdown.reduce((acc, i) => acc + i.count, 0) ?? 0
  const maxCategory = Math.max(
    1,
    ...(dashboard?.complaint_category_breakdown.map((c) => c.count) ?? [1]),
  )

  return (
    <div className="space-y-6">
      <section className="relative overflow-hidden rounded-2xl bg-gradient-to-br from-slate-900 via-slate-800 to-indigo-950 p-6 text-white shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-1.5">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-white/10 px-2.5 py-0.5 text-[11px] font-medium text-indigo-200">
              {primaryApt
                ? `Block ${primaryApt.block} · Unit ${primaryApt.unit_number}${
                    primaryApt.floor_number ? ` · Floor ${primaryApt.floor_number}` : ''
                  }`
                : 'Resident Portal'}
            </span>
            <h1 className="text-xl font-semibold tracking-tight sm:text-2xl">
              Welcome back, {user.display_name}
            </h1>
            <p className="max-w-xl text-xs text-slate-300 sm:text-sm">
              Real-time overview of your household, maintenance tickets, amenity bookings, and
              community announcements.
            </p>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => onNavigate('complaints')}
              className="inline-flex items-center gap-1.5 rounded-xl bg-white px-3.5 py-2 text-xs font-semibold text-slate-900 shadow-sm transition hover:bg-slate-100"
            >
              <Wrench className="h-3.5 w-3.5" />
              New Complaint
            </button>
            <button
              type="button"
              onClick={() => onNavigate('facilities')}
              className="inline-flex items-center gap-1.5 rounded-xl border border-white/20 bg-white/10 px-3.5 py-2 text-xs font-medium text-white transition hover:bg-white/20"
            >
              <Calendar className="h-3.5 w-3.5" />
              Book Facility
            </button>
            <button
              type="button"
              onClick={() => onNavigate('concierge')}
              className="inline-flex items-center gap-1.5 rounded-xl border border-indigo-400/30 bg-indigo-500/20 px-3.5 py-2 text-xs font-medium text-indigo-100 transition hover:bg-indigo-500/30"
            >
              <Bot className="h-3.5 w-3.5" />
              AI Concierge
            </button>
          </div>
        </div>
      </section>

      {user.role === 'resident' && user.apartments.length === 0 && onUserUpdated && (
        <LinkApartmentCard
          accessToken={accessToken}
          onLinked={onUserUpdated}
          compact
        />
      )}

      {error && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800">
          <span>{error}</span>
          <button
            type="button"
            onClick={onRefresh}
            className="rounded-lg bg-rose-700 px-3 py-1 font-medium text-white"
          >
            Retry
          </button>
        </div>
      )}

      {loading && !dashboard ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4].map((n) => (
            <div key={n} className="h-28 animate-pulse rounded-2xl border border-slate-200 bg-white" />
          ))}
        </div>
      ) : (
        <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <button
            type="button"
            onClick={() => onNavigate('profile')}
            className="group rounded-2xl border border-slate-200 bg-white p-5 text-left shadow-sm transition hover:border-slate-300"
          >
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-slate-500">Family Members</span>
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-50 text-emerald-600">
                <Users className="h-4 w-4" />
              </span>
            </div>
            <p className="mt-3 text-2xl font-bold text-slate-900">
              {dashboard?.total_family_members ?? 0}
            </p>
            <p className="mt-1 text-xs text-slate-500 group-hover:text-slate-700">
              Manage household members →
            </p>
          </button>

          <button
            type="button"
            onClick={() => onNavigate('activity')}
            className="group rounded-2xl border border-slate-200 bg-white p-5 text-left shadow-sm transition hover:border-slate-300"
          >
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-slate-500">Active Service Requests</span>
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
                <ClipboardList className="h-4 w-4" />
              </span>
            </div>
            <p className="mt-3 text-2xl font-bold text-slate-900">
              {dashboard?.active_service_requests ?? 0}
            </p>
            <p className="mt-1 text-xs text-slate-500 group-hover:text-slate-700">
              Complaints &amp; open grocery items →
            </p>
          </button>

          <button
            type="button"
            onClick={() => onNavigate('complaints')}
            className="group rounded-2xl border border-slate-200 bg-white p-5 text-left shadow-sm transition hover:border-slate-300"
          >
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-slate-500">Pending Maintenance</span>
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-amber-50 text-amber-600">
                <Wrench className="h-4 w-4" />
              </span>
            </div>
            <p className="mt-3 text-2xl font-bold text-slate-900">
              {dashboard?.pending_maintenance_complaints ?? 0}
            </p>
            <p className="mt-1 text-xs text-slate-500 group-hover:text-slate-700">
              Track repair status →
            </p>
          </button>

          <button
            type="button"
            onClick={() => onNavigate('facilities')}
            className="group rounded-2xl border border-slate-200 bg-white p-5 text-left shadow-sm transition hover:border-slate-300"
          >
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-slate-500">Upcoming Bookings</span>
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-sky-50 text-sky-600">
                <Calendar className="h-4 w-4" />
              </span>
            </div>
            <p className="mt-3 text-2xl font-bold text-slate-900">
              {dashboard?.upcoming_bookings ?? 0}
            </p>
            <p className="mt-1 text-xs text-slate-500 group-hover:text-slate-700">
              {dashboard?.unread_notifications
                ? `${dashboard.unread_notifications} unread alerts`
                : 'View reservations →'}
            </p>
          </button>
        </section>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-base font-semibold text-slate-900">Maintenance Status Breakdown</h2>
              <p className="text-xs text-slate-500">Live distribution across your requests</p>
            </div>
            <button
              type="button"
              onClick={onRefresh}
              disabled={loading}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
              Sync
            </button>
          </div>

          {totalComplaints === 0 ? (
            <div className="mt-6 rounded-xl border border-dashed border-slate-200 bg-slate-50 p-6 text-center text-xs text-slate-500">
              No maintenance complaints filed yet. Submit a request anytime to track live progress.
            </div>
          ) : (
            <div className="mt-5 space-y-4">
              <div className="flex h-3 w-full overflow-hidden rounded-full bg-slate-100">
                {(dashboard?.complaint_status_breakdown ?? []).map((item) => {
                  const pct = (item.count / totalComplaints) * 100
                  if (pct <= 0) return null
                  return (
                    <div
                      key={item.label}
                      style={{ width: `${pct}%` }}
                      className={STATUS_BAR_COLORS[item.label] ?? 'bg-slate-400'}
                      title={`${item.label}: ${item.count}`}
                    />
                  )
                })}
              </div>

              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                {(dashboard?.complaint_status_breakdown ?? []).map((item) => (
                  <div
                    key={item.label}
                    className="rounded-xl border border-slate-100 bg-slate-50 p-3"
                  >
                    <div className="flex items-center gap-1.5">
                      <span
                        className={`h-2.5 w-2.5 rounded-full ${STATUS_BAR_COLORS[item.label] ?? 'bg-slate-400'}`}
                      />
                      <span className="text-xs text-slate-600">{item.label}</span>
                    </div>
                    <p className="mt-1 text-lg font-semibold text-slate-900">{item.count}</p>
                  </div>
                ))}
              </div>

              {(dashboard?.complaint_category_breakdown.length ?? 0) > 0 && (
                <div className="space-y-2 border-t border-slate-100 pt-4">
                  <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                    Requests by Category
                  </p>
                  {dashboard?.complaint_category_breakdown.map((cat) => (
                    <div key={cat.label} className="flex items-center gap-3 text-xs">
                      <span className="w-24 truncate font-medium text-slate-700">{cat.label}</span>
                      <div className="h-2 flex-1 overflow-hidden rounded-full bg-slate-100">
                        <div
                          className="h-full rounded-full bg-indigo-600"
                          style={{ width: `${(cat.count / maxCategory) * 100}%` }}
                        />
                      </div>
                      <span className="w-6 text-right font-semibold text-slate-800">{cat.count}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </section>

        <section className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div>
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Megaphone className="h-4 w-4 text-indigo-600" />
                <h2 className="text-base font-semibold text-slate-900">Recent Announcements</h2>
              </div>
              <button
                type="button"
                onClick={() => onNavigate('community')}
                className="inline-flex items-center gap-1 text-xs font-medium text-indigo-600 hover:text-indigo-700"
              >
                Community Hub <ArrowRight className="h-3.5 w-3.5" />
              </button>
            </div>

            {!dashboard || dashboard.recent_announcements.length === 0 ? (
              <div className="mt-5 rounded-xl border border-dashed border-slate-200 bg-slate-50 p-6 text-center text-xs text-slate-500">
                No community announcements published yet.
              </div>
            ) : (
              <ul className="mt-4 space-y-2.5">
                {dashboard.recent_announcements.map((notice) => (
                  <li
                    key={notice.id}
                    className="rounded-xl border border-slate-100 bg-slate-50 p-3.5"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="flex items-center gap-1.5 text-sm font-semibold text-slate-900">
                        {notice.pinned && <Pin className="h-3.5 w-3.5 text-amber-600" />}
                        {notice.title}
                      </span>
                      <span className="rounded-md bg-white px-2 py-0.5 text-[10px] font-semibold uppercase text-slate-600 shadow-xs">
                        {notice.category}
                      </span>
                    </div>
                    <p className="mt-1 line-clamp-2 text-xs text-slate-600">{notice.content}</p>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="mt-5 rounded-xl border border-slate-200 bg-slate-50 p-4">
            <div className="flex items-center justify-between">
              <span className="flex items-center gap-1.5 text-xs font-semibold text-slate-700">
                <Bell className="h-3.5 w-3.5 text-emerald-600" />
                Next Upcoming Booking
              </span>
              <button
                type="button"
                onClick={() => onNavigate('facilities')}
                className="text-xs font-medium text-indigo-600 hover:underline"
              >
                Manage
              </button>
            </div>
            {dashboard?.next_booking ? (
              <div className="mt-2">
                <p className="text-sm font-semibold text-slate-900">
                  {dashboard.next_booking.facility_name ?? 'Facility Reservation'}
                </p>
                <p className="text-xs text-slate-500">
                  {new Date(dashboard.next_booking.start_at).toLocaleString()} →{' '}
                  {new Date(dashboard.next_booking.end_at).toLocaleTimeString()}
                </p>
              </div>
            ) : (
              <p className="mt-1.5 text-xs text-slate-500">
                No upcoming facility reservations scheduled.
              </p>
            )}
          </div>
        </section>
      </div>

      {/* Inline Resident AI Assistant */}
      <section className="rounded-2xl border border-indigo-200 bg-linear-to-br from-indigo-50/70 via-white to-slate-50 p-5 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
              <Bot className="h-4 w-4 text-indigo-600" />
              Resident AI Assistant
            </h2>
            <p className="text-xs text-slate-500">
              Ask in natural language to check your profile, book amenities, log maintenance, or
              analyze grocery group buys.
            </p>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {[
              'Show my profile and family count',
              'Check community notices',
              'Analyze grocery demand',
            ].map((q) => (
              <button
                key={q}
                type="button"
                onClick={() => setAiInput(q)}
                className="rounded-full border border-indigo-200 bg-white px-2.5 py-1 text-[11px] font-medium text-indigo-700 hover:bg-indigo-50"
              >
                {q}
              </button>
            ))}
          </div>
        </div>
        <form onSubmit={(e) => void handleQuickAsk(e)} className="mt-3 flex gap-2">
          <input
            value={aiInput}
            onChange={(e) => setAiInput(e.target.value)}
            placeholder="Ask Nestly AI (e.g. Check my bookings or Submit plumbing leak)..."
            className="flex-1 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs text-slate-800"
          />
          <button
            type="submit"
            disabled={aiBusy || !aiInput.trim()}
            className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
          >
            <Send className="h-3.5 w-3.5" />
            {aiBusy ? 'Running...' : 'Ask AI'}
          </button>
        </form>
        {aiErr && <p className="mt-2 text-xs text-rose-700">{aiErr}</p>}
        {aiReply && (
          <div className="mt-3 rounded-xl border border-indigo-100 bg-white p-3 text-xs text-slate-700">
            <span className="font-semibold text-indigo-700">
              [{aiReply.specialist_agent} · {aiReply.final_status}]
            </span>{' '}
            {aiReply.final_response}
          </div>
        )}
      </section>
    </div>
  )
}
