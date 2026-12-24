import { useEffect, useState } from 'react'
import {
  ArrowUpRight,
  Bell,
  Check,
  CheckCheck,
  Mail,
  RefreshCw,
  Settings2,
  Shield,
} from 'lucide-react'
import {
  ApiClientError,
  fetchNotificationPreferences,
  markAllNotificationsRead,
  markNotificationRead,
  updateNotificationPreferences,
} from '../lib/api'
import type {
  AuditLogEntry,
  CurrentUser,
  NotificationItem,
  NotificationPreference,
} from '../types/nestly'

interface NotificationsPanelProps {
  accessToken: string
  user: CurrentUser
  notifications: NotificationItem[]
  auditLogs: AuditLogEntry[]
  loading: boolean
  onRefresh: () => void
  onNavigate?: (tab: string) => void
}

const PRIORITY_BADGE: Record<string, string> = {
  urgent: 'bg-rose-100 text-rose-800 border-rose-200',
  high: 'bg-amber-100 text-amber-800 border-amber-200',
  normal: 'bg-slate-100 text-slate-700 border-slate-200',
  low: 'bg-slate-50 text-slate-500 border-slate-200',
}

export function NotificationsPanel({
  accessToken,
  user,
  notifications,
  auditLogs,
  loading,
  onRefresh,
  onNavigate,
}: NotificationsPanelProps) {
  const [busyId, setBusyId] = useState<string | null>(null)
  const [busyAll, setBusyAll] = useState(false)
  const [errMsg, setErrMsg] = useState<string | null>(null)
  const [categoryFilter, setCategoryFilter] = useState<
    'all' | 'maintenance' | 'security' | 'bookings' | 'grocery' | 'workflow'
  >('all')
  const [prefs, setPrefs] = useState<NotificationPreference | null>(null)
  const [savingPrefs, setSavingPrefs] = useState(false)

  useEffect(() => {
    void fetchNotificationPreferences(accessToken)
      .then(setPrefs)
      .catch(() => setPrefs(null))
  }, [accessToken])

  const filteredNotifications = notifications.filter((n) => {
    if (categoryFilter === 'all') return true
    const cat = (n.category || '').toLowerCase()
    const evt = n.event_type.toLowerCase()
    if (categoryFilter === 'maintenance') {
      return cat === 'maintenance' || evt.includes('work_order') || evt.includes('complaint')
    }
    if (categoryFilter === 'security') {
      return (
        cat === 'security' ||
        evt.includes('visitor') ||
        evt.includes('security') ||
        evt === 'delivery_arrived'
      )
    }
    if (categoryFilter === 'bookings') {
      return cat === 'bookings' || evt.includes('booking')
    }
    if (categoryFilter === 'grocery') {
      return (
        cat === 'grocery' ||
        evt.includes('group_order') ||
        evt.includes('grocery') ||
        evt.includes('order_') ||
        evt.includes('group_purchase') ||
        evt === 'delivery_notification'
      )
    }
    if (categoryFilter === 'workflow') {
      return cat === 'workflow' || evt.includes('workflow') || evt.includes('approval')
    }
    return true
  })

  async function handleMarkRead(id: string) {
    setBusyId(id)
    setErrMsg(null)
    try {
      await markNotificationRead(accessToken, id)
      onRefresh()
    } catch (err) {
      setErrMsg(err instanceof ApiClientError ? err.message : 'Could not update notification.')
    } finally {
      setBusyId(null)
    }
  }

  async function handleMarkAllRead() {
    setBusyAll(true)
    setErrMsg(null)
    try {
      await markAllNotificationsRead(accessToken)
      onRefresh()
    } catch (err) {
      setErrMsg(err instanceof ApiClientError ? err.message : 'Could not mark all notifications.')
    } finally {
      setBusyAll(false)
    }
  }

  async function handleTogglePref(
    key: 'in_app_enabled' | 'realtime_enabled' | 'email_enabled' | 'push_enabled',
    value: boolean,
  ) {
    if (key === 'push_enabled' && value && typeof window !== 'undefined' && 'Notification' in window) {
      try {
        await window.Notification.requestPermission()
      } catch {
        // ignore permission prompt restrictions
      }
    }
    setSavingPrefs(true)
    try {
      const updated = await updateNotificationPreferences(accessToken, { [key]: value })
      setPrefs(updated)
    } catch (err) {
      setErrMsg(err instanceof ApiClientError ? err.message : 'Failed to save preferences.')
    } finally {
      setSavingPrefs(false)
    }
  }

  const unreadCount = notifications.filter((n) => !n.read_at).length

  return (
    <div className="space-y-6">
      {/* Delivery Channels Preferences */}
      {prefs && (
        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
              <Settings2 className="h-4 w-4 text-indigo-600" />
              Notification Delivery Channels
            </h3>
            <span className="text-[11px] text-slate-500">
              {savingPrefs ? 'Saving...' : 'Notification Agent honors per-resident preferences'}
            </span>
          </div>
          <div className="mt-3 grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
            {(
              [
                { key: 'in_app_enabled', label: 'In-App Feed' },
                { key: 'realtime_enabled', label: 'Supabase Realtime' },
                { key: 'email_enabled', label: 'Email Alerts' },
                { key: 'push_enabled', label: 'Browser Push' },
              ] as const
            ).map((ch) => (
              <label
                key={ch.key}
                className="flex cursor-pointer items-center justify-between rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-medium text-slate-800"
              >
                <span>{ch.label}</span>
                <input
                  type="checkbox"
                  checked={prefs[ch.key]}
                  disabled={savingPrefs}
                  onChange={(e) => void handleTogglePref(ch.key, e.target.checked)}
                  className="h-4 w-4 accent-indigo-600"
                />
              </label>
            ))}
          </div>
        </section>
      )}

      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <Bell className="h-4 w-4 text-slate-700" />
              Notifications &amp; Delivery History
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">
              Multi-channel alerts routed by Nestly Notification Agent (In-App, Realtime, Email &amp;
              Push).
            </p>
          </div>
          <div className="flex items-center gap-2">
            {unreadCount > 0 && (
              <button
                type="button"
                disabled={busyAll}
                onClick={() => void handleMarkAllRead()}
                className="inline-flex items-center gap-1 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
              >
                <CheckCheck className="h-3.5 w-3.5" />
                Mark all read ({unreadCount})
              </button>
            )}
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
        </div>

        {errMsg && <p className="mt-3 text-xs text-rose-700">{errMsg}</p>}

        <div className="mt-4 flex flex-wrap gap-1.5">
          {(
            [
              { key: 'all', label: 'All Alerts' },
              { key: 'maintenance', label: 'Maintenance' },
              { key: 'security', label: 'Security Alerts' },
              { key: 'bookings', label: 'Bookings' },
              { key: 'grocery', label: 'Grocery Orders' },
              { key: 'workflow', label: 'Workflows' },
            ] as const
          ).map((tab) => (
            <button
              key={tab.key}
              type="button"
              onClick={() => setCategoryFilter(tab.key)}
              className={`rounded-full px-3 py-1 text-xs font-medium transition ${
                categoryFilter === tab.key
                  ? 'bg-slate-900 text-white'
                  : 'border border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {filteredNotifications.length === 0 ? (
          <div className="mt-5 rounded-xl border border-dashed border-slate-200 bg-slate-50 p-8 text-center">
            <Mail className="mx-auto h-6 w-6 text-slate-400" />
            <p className="mt-2 text-xs text-slate-500">
              No notifications in this category yet.
            </p>
          </div>
        ) : (
          <ul className="mt-4 space-y-2.5">
            {filteredNotifications.map((n) => (
              <li
                key={n.id}
                className={`flex flex-wrap items-center justify-between gap-3 rounded-xl border p-3.5 ${
                  n.read_at ? 'border-slate-200 bg-white' : 'border-indigo-200 bg-indigo-50/40'
                }`}
              >
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-semibold text-slate-900">{n.title}</span>
                    {n.priority && n.priority !== 'normal' && (
                      <span
                        className={`rounded border px-1.5 py-0.5 text-[10px] font-semibold uppercase ${PRIORITY_BADGE[n.priority] ?? PRIORITY_BADGE.normal}`}
                      >
                        {n.priority}
                      </span>
                    )}
                    <span
                      className={`rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase ${
                        n.channel === 'email_sink'
                          ? 'bg-amber-100 text-amber-800'
                          : 'bg-slate-100 text-slate-700'
                      }`}
                    >
                      {n.channel === 'email_sink' ? 'email_sink (simulated)' : n.channel}
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-slate-600">{n.body}</p>
                  <p className="mt-1 text-[11px] text-slate-400">
                    {new Date(n.sent_at).toLocaleString()}
                  </p>
                </div>

                <div className="flex items-center gap-2">
                  {onNavigate && n.deep_link && n.deep_link !== 'notifications' && (
                    <button
                      type="button"
                      onClick={() => onNavigate(n.deep_link!)}
                      className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-white px-2.5 py-1 text-xs font-medium text-indigo-700 hover:bg-indigo-50"
                    >
                      Open
                      <ArrowUpRight className="h-3.5 w-3.5" />
                    </button>
                  )}
                  {!n.read_at && (
                    <button
                      type="button"
                      disabled={busyId === n.id}
                      onClick={() => void handleMarkRead(n.id)}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                    >
                      <Check className="h-3.5 w-3.5" />
                      Mark read
                    </button>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      {user.role === 'admin' && (
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h3 className="flex items-center gap-2 text-base font-semibold text-slate-900">
            <Shield className="h-4 w-4 text-indigo-600" />
            Community Audit Trail (Admin)
          </h3>
          <p className="mt-0.5 text-xs text-slate-500">
            Immutable operational audit trail for approvals, assignments, bookings, and AI
            workflows.
          </p>

          {auditLogs.length === 0 ? (
            <p className="mt-4 text-xs text-slate-500">No audit events recorded yet.</p>
          ) : (
            <ul className="mt-4 space-y-2">
              {auditLogs.slice(0, 20).map((log) => (
                <li
                  key={log.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-100 bg-slate-50 px-3 py-2 text-xs"
                >
                  <div>
                    <span className="font-mono font-semibold text-slate-900">{log.action}</span>
                    <span className="ml-2 text-slate-500">
                      {log.entity_type}:{log.entity_id.slice(0, 8)}
                    </span>
                  </div>
                  <span className="text-slate-400">
                    {new Date(log.timestamp).toLocaleString()}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </div>
  )
}
