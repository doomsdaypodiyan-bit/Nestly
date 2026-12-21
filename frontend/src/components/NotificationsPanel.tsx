import { useState } from 'react'
import { Bell, Check, Mail, RefreshCw, Shield } from 'lucide-react'
import { ApiClientError, markNotificationRead } from '../lib/api'
import type { AuditLogEntry, CurrentUser, NotificationItem } from '../types/nestly'

interface NotificationsPanelProps {
  accessToken: string
  user: CurrentUser
  notifications: NotificationItem[]
  auditLogs: AuditLogEntry[]
  loading: boolean
  onRefresh: () => void
}

export function NotificationsPanel({
  accessToken,
  user,
  notifications,
  auditLogs,
  loading,
  onRefresh,
}: NotificationsPanelProps) {
  const [busyId, setBusyId] = useState<string | null>(null)
  const [errMsg, setErrMsg] = useState<string | null>(null)
  const [categoryFilter, setCategoryFilter] = useState<
    'all' | 'maintenance' | 'security' | 'bookings' | 'grocery'
  >('all')

  const filteredNotifications = notifications.filter((n) => {
    if (categoryFilter === 'all') return true
    const evt = n.event_type.toLowerCase()
    if (categoryFilter === 'maintenance') {
      return evt.includes('work_order') || evt.includes('complaint')
    }
    if (categoryFilter === 'security') {
      return evt.includes('visitor') || evt.includes('security') || evt === 'delivery_arrived'
    }
    if (categoryFilter === 'bookings') {
      return evt.includes('booking')
    }
    if (categoryFilter === 'grocery') {
      return (
        evt.includes('group_order') ||
        evt.includes('grocery') ||
        evt.includes('order_') ||
        evt.includes('group_purchase') ||
        evt === 'delivery_notification'
      )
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

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <Bell className="h-4 w-4 text-slate-700" />
              Notifications &amp; Simulated Email Sink
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">
              Real-time workflow updates and development <code className="rounded bg-slate-100 px-1">email_sink</code>{' '}
              records.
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

        {errMsg && <p className="mt-3 text-xs text-rose-700">{errMsg}</p>}

        <div className="mt-4 flex flex-wrap gap-1.5">
          {(
            [
              { key: 'all', label: 'All Alerts' },
              { key: 'maintenance', label: 'Maintenance' },
              { key: 'security', label: 'Security Alerts' },
              { key: 'bookings', label: 'Bookings' },
              { key: 'grocery', label: 'Grocery Orders' },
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
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-semibold text-slate-900">{n.title}</span>
                    <span
                      className={`rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase ${
                        n.channel === 'email_sink'
                          ? 'bg-amber-100 text-amber-800'
                          : 'bg-slate-100 text-slate-700'
                      }`}
                    >
                      {n.channel === 'email_sink' ? 'email_sink (simulated)' : 'in_app'}
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-slate-600">{n.body}</p>
                  <p className="mt-1 text-[11px] text-slate-400">
                    {new Date(n.sent_at).toLocaleString()}
                  </p>
                </div>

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
            Immutable operational audit trail for approvals, assignments, bookings, and AI suggestions.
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
