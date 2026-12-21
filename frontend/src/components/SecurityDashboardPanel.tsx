import { useEffect, useState } from 'react'
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Download,
  FileBarChart,
  LogIn,
  LogOut,
  Package,
  RefreshCw,
  ShieldCheck,
  Users,
} from 'lucide-react'
import {
  ApiClientError,
  fetchDailyVisitorReport,
  logVisitorGateEvent,
} from '../lib/api'
import type {
  CurrentUser,
  DailyVisitorReport,
  SecurityDashboardSummary,
  Visitor,
} from '../types/nestly'

interface SecurityDashboardPanelProps {
  accessToken: string
  user: CurrentUser
  dashboard: SecurityDashboardSummary | null
  visitors: Visitor[]
  loading: boolean
  onRefresh: () => void
  onNavigate: (tab: string) => void
}

export function SecurityDashboardPanel({
  accessToken,
  user,
  dashboard,
  visitors,
  loading,
  onRefresh,
  onNavigate,
}: SecurityDashboardPanelProps) {
  const [reportDate, setReportDate] = useState(new Date().toISOString().slice(0, 10))
  const [report, setReport] = useState<DailyVisitorReport | null>(null)
  const [reportBusy, setReportBusy] = useState(false)
  const [exitBusyId, setExitBusyId] = useState<string | null>(null)
  const [feedback, setFeedback] = useState<{ type: 'ok' | 'err'; msg: string } | null>(null)

  const currentlyInside = visitors.filter((v) => v.status === 'checked_in')

  useEffect(() => {
    setReportBusy(true)
    void fetchDailyVisitorReport(accessToken, reportDate)
      .then(setReport)
      .catch(() => setReport(null))
      .finally(() => setReportBusy(false))
  }, [accessToken, reportDate, visitors])

  async function handleQuickExit(visitorId: string) {
    setFeedback(null)
    setExitBusyId(visitorId)
    try {
      await logVisitorGateEvent(accessToken, visitorId, 'exit')
      setFeedback({ type: 'ok', msg: 'Visitor checked out and exit timestamp logged.' })
      onRefresh()
    } catch (err) {
      setFeedback({
        type: 'err',
        msg: err instanceof ApiClientError ? err.message : 'Failed to log exit.',
      })
    } finally {
      setExitBusyId(null)
    }
  }

  function handleDownloadCsv() {
    if (!report) return
    const header = [
      'Entry Reference',
      'Visitor Name',
      'Category',
      'Mobile',
      'Apartment',
      'Resident',
      'Status',
      'Expected At',
      'Checked In',
      'Checked Out',
    ]
    const rows = report.visitors.map((v) => [
      v.entry_reference ?? v.id.slice(0, 8),
      v.visitor_name,
      v.visitor_category,
      v.mobile_number ?? '',
      v.apartment_label ?? '',
      v.resident_name ?? '',
      v.status,
      v.expected_at,
      v.checked_in_at ?? '',
      v.checked_out_at ?? '',
    ])
    const csv = [header, ...rows]
      .map((line) => line.map((c) => `"${String(c).replace(/"/g, '""')}"`).join(','))
      .join('\n')
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `nestly-visitor-report-${report.report_date}.csv`
    link.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="space-y-6">
      <section className="rounded-2xl bg-gradient-to-br from-slate-900 via-slate-800 to-amber-950 p-6 text-white shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-500/20 px-2.5 py-0.5 text-[11px] font-medium text-amber-200">
              <ShieldCheck className="h-3.5 w-3.5" />
              Gate Command Center · {user.role.toUpperCase()}
            </span>
            <h1 className="mt-2 text-xl font-semibold sm:text-2xl">
              Security &amp; Gate Operations Dashboard
            </h1>
            <p className="mt-1 text-xs text-slate-300 sm:text-sm">
              Real-time monitoring of visitors, active gate occupancy, deliveries, and incident alerts.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => onNavigate('visitors')}
              className="rounded-xl bg-white px-3.5 py-2 text-xs font-semibold text-slate-900 hover:bg-slate-100"
            >
              Register Visitor
            </button>
            <button
              type="button"
              onClick={() => onNavigate('deliveries')}
              className="rounded-xl border border-white/20 bg-white/10 px-3.5 py-2 text-xs font-medium text-white hover:bg-white/20"
            >
              Log Delivery
            </button>
            <button
              type="button"
              onClick={() => onNavigate('security_alerts')}
              className="rounded-xl border border-rose-400/40 bg-rose-500/20 px-3.5 py-2 text-xs font-medium text-rose-100 hover:bg-rose-500/30"
            >
              Report Alert
            </button>
          </div>
        </div>
      </section>

      {feedback && (
        <div
          className={`flex items-start gap-2 rounded-xl border p-3 text-xs ${
            feedback.type === 'ok'
              ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
              : 'border-rose-200 bg-rose-50 text-rose-700'
          }`}
        >
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{feedback.msg}</span>
        </div>
      )}

      <section className="grid grid-cols-2 gap-4 lg:grid-cols-6">
        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
          <p className="text-[11px] font-medium text-slate-500">Visitors Today</p>
          <p className="mt-2 text-2xl font-bold text-slate-900">
            {dashboard?.total_visitors_today ?? 0}
          </p>
        </div>
        <div className="rounded-2xl border border-sky-200 bg-sky-50/60 p-4 shadow-xs">
          <p className="text-[11px] font-semibold text-sky-800">Currently Inside</p>
          <p className="mt-2 text-2xl font-bold text-sky-900">
            {dashboard?.currently_inside_visitors ?? 0}
          </p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
          <p className="text-[11px] font-medium text-slate-500">Expected Visitors</p>
          <p className="mt-2 text-2xl font-bold text-slate-900">
            {dashboard?.expected_visitors ?? 0}
          </p>
        </div>
        <div className="rounded-2xl border border-amber-200 bg-amber-50/60 p-4 shadow-xs">
          <p className="text-[11px] font-semibold text-amber-800">Pending Approvals</p>
          <p className="mt-2 text-2xl font-bold text-amber-900">
            {dashboard?.pending_visitor_approvals ?? 0}
          </p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
          <p className="text-[11px] font-medium text-slate-500">Deliveries Today</p>
          <p className="mt-2 text-2xl font-bold text-slate-900">
            {dashboard?.delivery_entries_today ?? 0}
          </p>
          <p className="text-[10px] text-slate-500">
            {dashboard?.active_deliveries_at_gate ?? 0} at gate
          </p>
        </div>
        <div className="rounded-2xl border border-rose-200 bg-rose-50/50 p-4 shadow-xs">
          <p className="text-[11px] font-semibold text-rose-800">Open Alerts</p>
          <p className="mt-2 text-2xl font-bold text-rose-900">
            {dashboard?.open_security_alerts ?? 0}
          </p>
        </div>
      </section>

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex items-center justify-between">
            <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <Users className="h-4 w-4 text-sky-600" />
              Visitors Currently Inside ({currentlyInside.length})
            </h2>
            <button
              type="button"
              onClick={onRefresh}
              disabled={loading}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-600"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
              Refresh
            </button>
          </div>

          {currentlyInside.length === 0 ? (
            <div className="mt-4 rounded-xl border border-dashed border-slate-200 bg-slate-50 p-6 text-center text-xs text-slate-500">
              No visitors are currently checked in inside the community.
            </div>
          ) : (
            <ul className="mt-4 space-y-2.5">
              {currentlyInside.map((v) => (
                <li
                  key={v.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-sky-100 bg-sky-50/40 p-3.5"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-semibold text-slate-900">{v.visitor_name}</span>
                      <span className="rounded bg-white px-1.5 py-0.5 font-mono text-[10px] font-semibold text-slate-700">
                        {v.entry_reference ?? v.id.slice(0, 8)}
                      </span>
                    </div>
                    <p className="text-xs text-slate-600">
                      {v.apartment_label ?? 'Unit'} · {v.visitor_category.replace('_', ' ')}
                      {v.vehicle_number ? ` · Vehicle: ${v.vehicle_number}` : ''}
                    </p>
                    <p className="mt-0.5 text-[11px] text-slate-400">
                      Entered:{' '}
                      {v.checked_in_at
                        ? new Date(v.checked_in_at).toLocaleTimeString()
                        : new Date(v.updated_at).toLocaleTimeString()}
                    </p>
                  </div>
                  {user.role === 'security' && (
                    <button
                      type="button"
                      disabled={exitBusyId === v.id}
                      onClick={() => void handleQuickExit(v.id)}
                      className="inline-flex items-center gap-1 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
                    >
                      <LogOut className="h-3.5 w-3.5" />
                      Log Exit
                    </button>
                  )}
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
            <Clock className="h-4 w-4 text-slate-700" />
            Recent Gate Activities
          </h2>
          {!dashboard || dashboard.recent_gate_activities.length === 0 ? (
            <div className="mt-4 rounded-xl border border-dashed border-slate-200 bg-slate-50 p-6 text-center text-xs text-slate-500">
              No gate entry or exit scans recorded yet.
            </div>
          ) : (
            <ul className="mt-4 space-y-2">
              {dashboard.recent_gate_activities.map((log) => (
                <li
                  key={log.id}
                  className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50 px-3.5 py-2.5 text-xs"
                >
                  <div className="flex items-center gap-2.5">
                    {log.event_type === 'entry' ? (
                      <LogIn className="h-4 w-4 text-emerald-600" />
                    ) : (
                      <LogOut className="h-4 w-4 text-slate-600" />
                    )}
                    <div>
                      <span className="font-semibold text-slate-900">
                        {log.visitor_name ?? `Visitor ${log.visitor_id.slice(0, 8)}`}
                      </span>
                      <span className="ml-2 text-slate-500">
                        {log.apartment_label ?? ''} ·{' '}
                        <strong className="uppercase">{log.event_type}</strong>
                      </span>
                    </div>
                  </div>
                  <span className="text-[11px] text-slate-400">
                    {new Date(log.event_at).toLocaleTimeString()}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <FileBarChart className="h-4 w-4 text-indigo-600" />
              Daily Visitor Report
            </h2>
            <p className="text-xs text-slate-500">
              Authorized summary &amp; CSV export of visitor traffic for any date.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <input
              type="date"
              value={reportDate}
              onChange={(e) => setReportDate(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
            />
            <button
              type="button"
              disabled={!report || reportBusy}
              onClick={handleDownloadCsv}
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
            >
              <Download className="h-3.5 w-3.5" />
              Export CSV
            </button>
          </div>
        </div>

        {report && (
          <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-6">
            <div className="rounded-xl bg-slate-50 p-3 text-xs">
              <span className="text-slate-500">Total</span>
              <p className="mt-1 text-lg font-bold text-slate-900">{report.total_visitors}</p>
            </div>
            <div className="rounded-xl bg-sky-50 p-3 text-xs">
              <span className="text-sky-700">Checked In</span>
              <p className="mt-1 text-lg font-bold text-sky-900">{report.checked_in_count}</p>
            </div>
            <div className="rounded-xl bg-slate-50 p-3 text-xs">
              <span className="text-slate-500">Checked Out</span>
              <p className="mt-1 text-lg font-bold text-slate-900">{report.checked_out_count}</p>
            </div>
            <div className="rounded-xl bg-amber-50 p-3 text-xs">
              <span className="text-amber-700">Pending</span>
              <p className="mt-1 text-lg font-bold text-amber-900">{report.pending_count}</p>
            </div>
            <div className="rounded-xl bg-emerald-50 p-3 text-xs">
              <span className="text-emerald-700">Approved</span>
              <p className="mt-1 text-lg font-bold text-emerald-900">{report.approved_count}</p>
            </div>
            <div className="rounded-xl bg-rose-50 p-3 text-xs">
              <span className="text-rose-700">Rejected</span>
              <p className="mt-1 text-lg font-bold text-rose-900">{report.rejected_count}</p>
            </div>
          </div>
        )}
      </section>

      {dashboard && dashboard.open_security_alerts > 0 && (
        <div className="flex items-center justify-between rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-900">
          <span className="flex items-center gap-2 font-medium">
            <AlertTriangle className="h-4 w-4 text-rose-600" />
            {dashboard.open_security_alerts} active security alert(s) require attention.
          </span>
          <button
            type="button"
            onClick={() => onNavigate('security_alerts')}
            className="rounded-lg bg-rose-700 px-3 py-1 font-medium text-white"
          >
            Review Alerts
          </button>
        </div>
      )}

      {dashboard && dashboard.active_deliveries_at_gate > 0 && (
        <div className="flex items-center justify-between rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900">
          <span className="flex items-center gap-2 font-medium">
            <Package className="h-4 w-4 text-amber-700" />
            {dashboard.active_deliveries_at_gate} parcel/delivery item(s) waiting for collection.
          </span>
          <button
            type="button"
            onClick={() => onNavigate('deliveries')}
            className="rounded-lg bg-amber-700 px-3 py-1 font-medium text-white"
          >
            Manage Deliveries
          </button>
        </div>
      )}
    </div>
  )
}
