import { useCallback, useEffect, useState, type FormEvent } from 'react'
import {
  Activity,
  AlertCircle,
  Ban,
  Bot,
  Building2,
  CheckCircle2,
  Clock,
  Mail,
  Play,
  Power,
  RefreshCw,
  RotateCcw,
  ShieldCheck,
  Trash2,
  UserCheck,
  UserPlus,
  Users,
  Workflow,
  XCircle,
} from 'lucide-react'
import {
  ApiClientError,
  assignResidentApartment,
  cancelWorkflowExecution,
  decideApproval,
  fetchAdminUsers,
  fetchAiControlDashboard,
  fetchApartments,
  inviteStaffMember,
  retryWorkflowExecution,
  revokeStaffInvitation,
  toggleAiAgent,
  triggerWorkflow,
  updateAdminUserRole,
  updateAdminUserStatus,
} from '../lib/api'
import type {
  AIControlCenterDashboard,
  AccountStatus,
  ApartmentRecord,
  CurrentUser,
  StaffInvitation,
  UserRole,
} from '../types/nestly'

interface AIControlCenterPanelProps {
  accessToken: string
  user: CurrentUser
  onRefreshParent: () => void
}

type ControlView = 'agents' | 'workflows' | 'approvals' | 'logs' | 'residents'

const TRIGGER_OPTIONS = [
  'visitor_registered',
  'visitor_approved',
  'booking_created',
  'booking_cancelled',
  'grocery_order_placed',
  'group_purchase_target_reached',
  'complaint_submitted',
  'ticket_assigned',
  'ticket_completed',
  'emergency_incident_reported',
] as const

function statusPill(st: string): string {
  switch (st) {
    case 'completed':
    case 'approved':
    case 'active':
    case 'registered':
      return 'border-emerald-200 bg-emerald-50 text-emerald-700'
    case 'waiting_approval':
    case 'pending_approval':
    case 'pending':
    case 'invited':
      return 'border-amber-200 bg-amber-50 text-amber-800'
    case 'failed':
    case 'rejected':
    case 'blocked':
    case 'suspended':
    case 'revoked':
      return 'border-rose-200 bg-rose-50 text-rose-700'
    case 'running':
    case 'queued':
      return 'border-sky-200 bg-sky-50 text-sky-700'
    case 'deactivated':
    default:
      return 'border-slate-200 bg-slate-100 text-slate-600'
  }
}

export function AIControlCenterPanel({
  accessToken,
  user,
  onRefreshParent,
}: AIControlCenterPanelProps) {
  const [view, setView] = useState<ControlView>('agents')
  const [data, setData] = useState<AIControlCenterDashboard | null>(null)
  const [loading, setLoading] = useState(true)
  const [busyKey, setBusyKey] = useState<string | null>(null)
  const [banner, setBanner] = useState<{ kind: 'ok' | 'err'; text: string } | null>(null)
  const [expandedWfId, setExpandedWfId] = useState<string | null>(null)

  // Manual trigger form
  const [trigEvent, setTrigEvent] = useState<string>('complaint_submitted')
  const [trigEntityId, setTrigEntityId] = useState<string>('demo-entity-001')
  const [trigFail, setTrigFail] = useState(false)
  const [approvalNotes, setApprovalNotes] = useState<Record<string, string>>({})
  const [adminUsers, setAdminUsers] = useState<CurrentUser[]>([])
  const [invitations, setInvitations] = useState<StaffInvitation[]>([])
  const [allApartments, setAllApartments] = useState<ApartmentRecord[]>([])
  const [assignResidentId, setAssignResidentId] = useState('')
  const [assignApartmentId, setAssignApartmentId] = useState('')
  const [assignRel, setAssignRel] = useState<'owner' | 'tenant' | 'family'>('owner')

  // Staff invite & user directory controls
  const [inviteEmail, setInviteEmail] = useState('')
  const [inviteRole, setInviteRole] = useState<'security' | 'maintenance'>('security')
  const [inviteDisplayName, setInviteDisplayName] = useState('')
  const [inviteSkills, setInviteSkills] = useState('plumbing, electrical')
  const [roleFilter, setRoleFilter] = useState<'all' | UserRole>('all')
  const [statusFilter, setStatusFilter] = useState<'all' | AccountStatus>('all')
  const [roleDrafts, setRoleDrafts] = useState<Record<string, UserRole>>({})

  const loadDashboard = useCallback(async () => {
    setLoading(true)
    try {
      const [res, directory, aptList] = await Promise.all([
        fetchAiControlDashboard(accessToken),
        fetchAdminUsers(accessToken).catch(() => ({
          users: [] as CurrentUser[],
          invitations: [] as StaffInvitation[],
        })),
        fetchApartments(accessToken).catch(() => [] as ApartmentRecord[]),
      ])
      setData(res)
      setAdminUsers(directory.users)
      setInvitations(directory.invitations)
      setAllApartments(aptList)
      const resList = directory.users.filter((u) => u.role === 'resident')
      if (!assignResidentId && resList[0]) {
        const unlinked = resList.find((r) => r.apartments.length === 0) ?? resList[0]
        setAssignResidentId(unlinked.id)
      }
      if (!assignApartmentId && aptList[0]) {
        setAssignApartmentId(aptList[0].id)
      }
    } catch (err) {
      setBanner({
        kind: 'err',
        text: err instanceof ApiClientError ? err.message : 'Unable to load AI Control Center.',
      })
    } finally {
      setLoading(false)
    }
  }, [accessToken, assignApartmentId, assignResidentId])

  useEffect(() => {
    if (user.role === 'admin') {
      void loadDashboard()
    }
  }, [loadDashboard, user.role])

  async function handleToggleAgent(agentKey: string, nextEnabled: boolean) {
    setBusyKey(`agent-${agentKey}`)
    setBanner(null)
    try {
      await toggleAiAgent(accessToken, agentKey, nextEnabled)
      setBanner({
        kind: 'ok',
        text: `Agent '${agentKey}' ${nextEnabled ? 'enabled' : 'disabled'}.`,
      })
      await loadDashboard()
    } catch (err) {
      setBanner({
        kind: 'err',
        text: err instanceof ApiClientError ? err.message : 'Failed to toggle agent.',
      })
    } finally {
      setBusyKey(null)
    }
  }

  async function handleTriggerWorkflow(e: FormEvent) {
    e.preventDefault()
    setBusyKey('trigger')
    setBanner(null)
    try {
      const wf = await triggerWorkflow(accessToken, {
        trigger_event: trigEvent,
        entity_type: trigEvent.split('_')[0] || 'event',
        entity_id: trigEntityId.trim() || 'manual-001',
        simulate_failure: trigFail,
      })
      setExpandedWfId(wf.id)
      setBanner({
        kind: 'ok',
        text: `Workflow ${wf.workflow_key} finished with status '${wf.status}'.`,
      })
      await loadDashboard()
      onRefreshParent()
    } catch (err) {
      setBanner({
        kind: 'err',
        text: err instanceof ApiClientError ? err.message : 'Workflow trigger failed.',
      })
    } finally {
      setBusyKey(null)
    }
  }

  async function handleRetry(wfId: string) {
    setBusyKey(`retry-${wfId}`)
    setBanner(null)
    try {
      const res = await retryWorkflowExecution(accessToken, wfId)
      setBanner({ kind: 'ok', text: `Retried workflow -> status '${res.status}'.` })
      await loadDashboard()
    } catch (err) {
      setBanner({
        kind: 'err',
        text: err instanceof ApiClientError ? err.message : 'Retry failed.',
      })
    } finally {
      setBusyKey(null)
    }
  }

  async function handleCancel(wfId: string) {
    setBusyKey(`cancel-${wfId}`)
    setBanner(null)
    try {
      await cancelWorkflowExecution(accessToken, wfId)
      setBanner({ kind: 'ok', text: 'Workflow cancelled.' })
      await loadDashboard()
    } catch (err) {
      setBanner({
        kind: 'err',
        text: err instanceof ApiClientError ? err.message : 'Cancel failed.',
      })
    } finally {
      setBusyKey(null)
    }
  }

  async function handleDecide(approvalId: string, decision: 'approved' | 'rejected') {
    setBusyKey(`ap-${approvalId}`)
    setBanner(null)
    try {
      await decideApproval(accessToken, approvalId, decision, approvalNotes[approvalId])
      setBanner({ kind: 'ok', text: `Approval request ${decision}.` })
      await loadDashboard()
      onRefreshParent()
    } catch (err) {
      setBanner({
        kind: 'err',
        text: err instanceof ApiClientError ? err.message : 'Approval action failed.',
      })
    } finally {
      setBusyKey(null)
    }
  }

  async function handleAssignResidentUnit(e: FormEvent) {
    e.preventDefault()
    if (!assignResidentId || !assignApartmentId) return
    setBusyKey('assign-unit')
    setBanner(null)
    try {
      const updated = await assignResidentApartment(accessToken, {
        resident_id: assignResidentId,
        apartment_id: assignApartmentId,
        relationship: assignRel,
      })
      setBanner({
        kind: 'ok',
        text: `Assigned apartment to ${updated.display_name}.`,
      })
      await loadDashboard()
      onRefreshParent()
    } catch (err) {
      setBanner({
        kind: 'err',
        text: err instanceof ApiClientError ? err.message : 'Failed to assign unit.',
      })
    } finally {
      setBusyKey(null)
    }
  }

  async function handleInviteStaff(e: FormEvent) {
    e.preventDefault()
    if (!inviteEmail.trim()) return
    setBusyKey('invite-staff')
    setBanner(null)
    try {
      const skillsList =
        inviteRole === 'maintenance'
          ? inviteSkills
              .split(',')
              .map((s) => s.trim())
              .filter(Boolean)
          : []
      const created = await inviteStaffMember(accessToken, {
        email: inviteEmail.trim(),
        role: inviteRole,
        display_name: inviteDisplayName.trim() || undefined,
        skills: skillsList,
        redirect_url: window.location.origin,
      })
      setBanner({
        kind: 'ok',
        text: created.email_sent
          ? `Invitation email sent to ${created.email} (${created.invited_role}).`
          : `Invitation recorded for ${created.email} (${created.invited_role}). ${created.note ?? 'They can sign up or sign in with Google using this email.'}`,
      })
      setInviteEmail('')
      setInviteDisplayName('')
      await loadDashboard()
    } catch (err) {
      setBanner({
        kind: 'err',
        text: err instanceof ApiClientError ? err.message : 'Failed to invite staff member.',
      })
    } finally {
      setBusyKey(null)
    }
  }

  async function handleRevokeInvitation(invitationId: string) {
    setBusyKey(`revoke-${invitationId}`)
    setBanner(null)
    try {
      await revokeStaffInvitation(accessToken, invitationId)
      setBanner({ kind: 'ok', text: 'Staff invitation revoked.' })
      await loadDashboard()
    } catch (err) {
      setBanner({
        kind: 'err',
        text: err instanceof ApiClientError ? err.message : 'Failed to revoke invitation.',
      })
    } finally {
      setBusyKey(null)
    }
  }

  async function handleStatusAction(
    targetUser: CurrentUser,
    nextStatus: AccountStatus,
  ) {
    setBusyKey(`status-${targetUser.id}`)
    setBanner(null)
    try {
      const updated = await updateAdminUserStatus(accessToken, targetUser.id, {
        status: nextStatus,
      })
      setBanner({
        kind: 'ok',
        text: `${updated.display_name} status updated to '${updated.status}'.`,
      })
      await loadDashboard()
      onRefreshParent()
    } catch (err) {
      setBanner({
        kind: 'err',
        text: err instanceof ApiClientError ? err.message : 'Status update failed.',
      })
    } finally {
      setBusyKey(null)
    }
  }

  async function handleRoleChange(targetUser: CurrentUser) {
    const nextRole = roleDrafts[targetUser.id] ?? targetUser.role
    if (nextRole === targetUser.role) return
    setBusyKey(`role-${targetUser.id}`)
    setBanner(null)
    try {
      const updated = await updateAdminUserRole(accessToken, targetUser.id, {
        role: nextRole,
        skills: nextRole === 'maintenance' ? targetUser.skills : undefined,
      })
      setBanner({
        kind: 'ok',
        text: `${updated.display_name} role updated to '${updated.role}'.`,
      })
      await loadDashboard()
      onRefreshParent()
    } catch (err) {
      setBanner({
        kind: 'err',
        text: err instanceof ApiClientError ? err.message : 'Role update failed.',
      })
    } finally {
      setBusyKey(null)
    }
  }

  if (user.role !== 'admin') {
    return (
      <div className="rounded-2xl border border-rose-200 bg-rose-50 p-6 text-xs text-rose-800">
        Administrator privileges are required to view the AI Agent Control Center.
      </div>
    )
  }

  const pendingApprovals = (data?.approvals ?? []).filter((a) => a.status === 'pending')
  const historyApprovals = (data?.approvals ?? []).filter((a) => a.status !== 'pending')
  const residents = adminUsers.filter((u) => u.role === 'resident')
  const pendingStaffCount = adminUsers.filter((u) => u.status === 'pending').length
  const filteredUsers = adminUsers.filter((u) => {
    if (roleFilter !== 'all' && u.role !== roleFilter) return false
    if (statusFilter !== 'all' && u.status !== statusFilter) return false
    return true
  })

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-900 text-white">
              <Bot className="h-5 w-5" />
            </span>
            <div>
              <h2 className="text-base font-semibold text-slate-900">
                AI Agent Control Center &amp; Workflow Engine
              </h2>
              <p className="text-xs text-slate-500">
                Manage specialist agents, inspect automated workflow steps, approve checkpoints, and
                review scrubbed execution trails.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => void loadDashboard()}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>

        {/* 6 KPI Dashboard Cards */}
        <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          {[
            { label: 'Total Agents', value: data?.total_agents ?? 0, color: 'text-slate-900' },
            { label: 'Active Agents', value: data?.active_agents ?? 0, color: 'text-emerald-700' },
            {
              label: 'Workflows Executed',
              value: data?.workflows_executed ?? 0,
              color: 'text-indigo-700',
            },
            {
              label: 'Successful Runs',
              value: data?.successful_executions ?? 0,
              color: 'text-emerald-700',
            },
            {
              label: 'Failed Executions',
              value: data?.failed_executions ?? 0,
              color: 'text-rose-700',
            },
            {
              label: 'Pending Approvals',
              value: data?.pending_approvals ?? 0,
              color: 'text-amber-700',
            },
          ].map((card) => (
            <div
              key={card.label}
              className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5"
            >
              <p className="text-[11px] font-medium text-slate-500">{card.label}</p>
              <p className={`mt-1 text-xl font-bold ${card.color}`}>{card.value}</p>
            </div>
          ))}
        </div>

        {/* Sub-navigation */}
        <div className="mt-4 flex flex-wrap gap-1.5 border-t border-slate-100 pt-3">
          {(
            [
              { id: 'agents', label: `Agent Management (${data?.agents.length ?? 0})`, icon: Bot },
              {
                id: 'workflows',
                label: `Workflow Monitoring (${data?.workflow_executions.length ?? 0})`,
                icon: Workflow,
              },
              {
                id: 'approvals',
                label: `Approvals (${pendingApprovals.length} pending)`,
                icon: ShieldCheck,
              },
              {
                id: 'logs',
                label: `Activity Logs (${data?.tool_logs.length ?? 0})`,
                icon: Activity,
              },
              {
                id: 'residents',
                label: `User Management (${adminUsers.length}${pendingStaffCount > 0 ? ` · ${pendingStaffCount} pending` : ''})`,
                icon: Users,
              },
            ] as const
          ).map((t) => {
            const Icon = t.icon
            const active = view === t.id
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => setView(t.id)}
                className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-medium transition ${
                  active
                    ? 'bg-slate-900 text-white'
                    : 'bg-slate-50 text-slate-600 hover:bg-slate-100'
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {t.label}
              </button>
            )
          })}
        </div>
      </div>

      {banner && (
        <div
          className={`flex items-center gap-2 rounded-xl border px-4 py-3 text-xs font-medium ${
            banner.kind === 'ok'
              ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
              : 'border-rose-200 bg-rose-50 text-rose-800'
          }`}
        >
          {banner.kind === 'ok' ? (
            <CheckCircle2 className="h-4 w-4 shrink-0" />
          ) : (
            <AlertCircle className="h-4 w-4 shrink-0" />
          )}
          <span>{banner.text}</span>
        </div>
      )}

      {/* VIEW 1: AGENT MANAGEMENT */}
      {view === 'agents' && (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {(data?.agents ?? []).map((ag) => (
            <div
              key={ag.agent_key}
              className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 shadow-xs"
            >
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span className="rounded-full bg-indigo-50 px-2 py-0.5 text-[10px] font-semibold uppercase text-indigo-700">
                      {ag.domain}
                    </span>
                    <h3 className="mt-1.5 text-sm font-semibold text-slate-900">
                      {ag.display_name}
                    </h3>
                  </div>
                  <span
                    className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold ${
                      ag.enabled
                        ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
                        : 'border-rose-200 bg-rose-50 text-rose-700'
                    }`}
                  >
                    {ag.enabled ? 'Active' : 'Disabled'}
                  </span>
                </div>
                <p className="mt-2 text-xs text-slate-600">{ag.description}</p>
                <ul className="mt-3 space-y-1">
                  {ag.responsibilities.map((r, i) => (
                    <li key={i} className="flex items-start gap-1.5 text-[11px] text-slate-500">
                      <CheckCircle2 className="mt-0.5 h-3 w-3 shrink-0 text-emerald-600" />
                      <span>{r}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3">
                <span className="font-mono text-[11px] text-slate-400">{ag.agent_key}</span>
                <button
                  type="button"
                  disabled={busyKey === `agent-${ag.agent_key}`}
                  onClick={() => void handleToggleAgent(ag.agent_key, !ag.enabled)}
                  className={`inline-flex items-center gap-1 rounded-xl px-3 py-1.5 text-xs font-semibold transition ${
                    ag.enabled
                      ? 'border border-rose-200 bg-rose-50 text-rose-700 hover:bg-rose-100'
                      : 'bg-emerald-600 text-white hover:bg-emerald-700'
                  }`}
                >
                  <Power className="h-3.5 w-3.5" />
                  {ag.enabled ? 'Disable' : 'Enable'}
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* VIEW 2: WORKFLOW MONITORING */}
      {view === 'workflows' && (
        <div className="space-y-5">
          <form
            onSubmit={(e) => void handleTriggerWorkflow(e)}
            className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-3"
          >
            <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
              <Play className="h-4 w-4 text-indigo-600" />
              Trigger Event-Driven Workflow
            </h3>
            <div className="grid gap-3 sm:grid-cols-4">
              <select
                value={trigEvent}
                onChange={(e) => setTrigEvent(e.target.value)}
                className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
              >
                {TRIGGER_OPTIONS.map((ev) => (
                  <option key={ev} value={ev}>
                    {ev}
                  </option>
                ))}
              </select>
              <input
                value={trigEntityId}
                onChange={(e) => setTrigEntityId(e.target.value)}
                placeholder="Entity ID"
                required
                className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
              />
              <label className="flex items-center gap-2 rounded-xl border border-slate-200 px-3 py-2 text-xs text-slate-700">
                <input
                  type="checkbox"
                  checked={trigFail}
                  onChange={(e) => setTrigFail(e.target.checked)}
                />
                Simulate failure (test retry)
              </label>
              <button
                type="submit"
                disabled={busyKey === 'trigger'}
                className="rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800"
              >
                Execute Workflow
              </button>
            </div>
          </form>

          {(data?.workflow_executions ?? []).length === 0 ? (
            <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center text-xs text-slate-500">
              No workflows executed yet. Actions across Resident, Security, Booking, and Grocery
              automatically record workflow executions here.
            </div>
          ) : (
            <div className="space-y-3">
              {(data?.workflow_executions ?? []).map((wf) => {
                const expanded = expandedWfId === wf.id
                return (
                  <div
                    key={wf.id}
                    className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs space-y-3"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-mono text-xs font-bold text-slate-900">
                            {wf.workflow_key}
                          </span>
                          <span
                            className={`rounded-full border px-2.5 py-0.5 text-[10px] font-semibold uppercase ${statusPill(wf.status)}`}
                          >
                            {wf.status.replace(/_/g, ' ')}
                          </span>
                          <span className="text-[11px] text-slate-500">
                            Trigger: {wf.trigger_event} · Retries: {wf.retry_count}/{wf.max_retries}
                          </span>
                        </div>
                        <p className="mt-0.5 text-[11px] text-slate-400">
                          {wf.entity_type}:{wf.entity_id} · {new Date(wf.created_at).toLocaleString()}
                        </p>
                      </div>

                      <div className="flex flex-wrap items-center gap-2">
                        {wf.status === 'failed' && wf.retry_count < wf.max_retries && (
                          <button
                            type="button"
                            disabled={busyKey === `retry-${wf.id}`}
                            onClick={() => void handleRetry(wf.id)}
                            className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
                          >
                            <RotateCcw className="h-3.5 w-3.5" />
                            Retry
                          </button>
                        )}
                        {(wf.status === 'running' ||
                          wf.status === 'queued' ||
                          wf.status === 'waiting_approval') && (
                          <button
                            type="button"
                            disabled={busyKey === `cancel-${wf.id}`}
                            onClick={() => void handleCancel(wf.id)}
                            className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-rose-50 px-3 py-1.5 text-xs font-medium text-rose-700"
                          >
                            <XCircle className="h-3.5 w-3.5" />
                            Cancel
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => setExpandedWfId(expanded ? null : wf.id)}
                          className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                        >
                          {expanded ? 'Hide Steps' : `Inspect Steps (${wf.steps.length})`}
                        </button>
                      </div>
                    </div>

                    {wf.error_message && (
                      <p className="rounded-lg bg-rose-50 px-3 py-2 text-xs text-rose-700">
                        {wf.error_message}
                      </p>
                    )}

                    {expanded && (
                      <div className="space-y-2 border-t border-slate-100 pt-3">
                        {wf.steps.map((st) => (
                          <div
                            key={st.id}
                            className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-slate-50 px-3 py-2 text-xs"
                          >
                            <div>
                              <span className="font-semibold text-slate-900">
                                {st.step_order}. {st.step_name}
                              </span>
                              <span className="ml-2 font-mono text-[11px] text-slate-500">
                                {st.agent_key} · {st.tool_name} ({st.duration_ms}ms)
                              </span>
                              {st.error_message && (
                                <p className="text-[11px] text-rose-600">{st.error_message}</p>
                              )}
                            </div>
                            <span
                              className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold ${statusPill(st.status)}`}
                            >
                              {st.status}
                            </span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
          )}
        </div>
      )}

      {/* VIEW 3: HUMAN APPROVAL CHECKPOINTS */}
      {view === 'approvals' && (
        <div className="space-y-6">
          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-3">
            <h3 className="text-sm font-semibold text-slate-900">
              Pending Human Approval Requests ({pendingApprovals.length})
            </h3>
            {pendingApprovals.length === 0 ? (
              <p className="text-xs text-slate-500">No pending approval checkpoints.</p>
            ) : (
              <div className="space-y-3">
                {pendingApprovals.map((ap) => (
                  <div
                    key={ap.id}
                    className="rounded-xl border border-amber-200 bg-amber-50/40 p-4 text-xs space-y-3"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-semibold uppercase text-amber-900">
                          {ap.request_type.replace(/_/g, ' ')}
                        </span>
                        <h4 className="mt-1 text-sm font-semibold text-slate-900">{ap.title}</h4>
                        <p className="mt-0.5 text-slate-600">{ap.description}</p>
                      </div>
                      <span className="text-[11px] text-slate-500">
                        Role: {ap.assigned_role}
                      </span>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <input
                        value={approvalNotes[ap.id] ?? ''}
                        onChange={(e) =>
                          setApprovalNotes((prev) => ({ ...prev, [ap.id]: e.target.value }))
                        }
                        placeholder="Decision note (optional)"
                        className="flex-1 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs"
                      />
                      <button
                        type="button"
                        disabled={busyKey === `ap-${ap.id}`}
                        onClick={() => void handleDecide(ap.id, 'approved')}
                        className="rounded-xl bg-emerald-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700"
                      >
                        Approve
                      </button>
                      <button
                        type="button"
                        disabled={busyKey === `ap-${ap.id}`}
                        onClick={() => void handleDecide(ap.id, 'rejected')}
                        className="rounded-xl border border-rose-200 bg-white px-4 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-50"
                      >
                        Reject
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>

          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-3">
            <h3 className="text-sm font-semibold text-slate-900">
              Approval History ({historyApprovals.length})
            </h3>
            {historyApprovals.length === 0 ? (
              <p className="text-xs text-slate-500">No resolved approval history yet.</p>
            ) : (
              <ul className="space-y-2">
                {historyApprovals.map((ap) => (
                  <li
                    key={ap.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-100 bg-slate-50 px-3.5 py-2.5 text-xs"
                  >
                    <div>
                      <p className="font-semibold text-slate-900">{ap.title}</p>
                      <p className="text-[11px] text-slate-500">
                        {ap.decision_note || ap.description}
                      </p>
                    </div>
                    <span
                      className={`rounded-full border px-2.5 py-0.5 text-[10px] font-semibold uppercase ${statusPill(ap.status)}`}
                    >
                      {ap.status}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      )}

      {/* VIEW 4: SCRUBBED ACTIVITY & TOOL LOGS */}
      {view === 'logs' && (
        <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white shadow-xs">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold text-slate-600">
              <tr>
                <th className="px-4 py-3">Agent</th>
                <th className="px-4 py-3">Tool Executed</th>
                <th className="px-4 py-3">Input Summary</th>
                <th className="px-4 py-3">Result Summary</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Duration</th>
                <th className="px-4 py-3">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(data?.tool_logs ?? []).length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-slate-500">
                    No AI agent execution logs recorded yet.
                  </td>
                </tr>
              ) : (
                (data?.tool_logs ?? []).map((log) => {
                  const ms =
                    log.finished_at && log.started_at
                      ? Math.max(
                          0,
                          new Date(log.finished_at).getTime() - new Date(log.started_at).getTime(),
                        )
                      : 0
                  return (
                    <tr key={log.id}>
                      <td className="px-4 py-3 font-medium text-slate-900">{log.agent}</td>
                      <td className="px-4 py-3 font-mono text-[11px] text-indigo-700">
                        {log.tool}
                      </td>
                      <td className="max-w-xs truncate px-4 py-3 text-[11px] text-slate-500">
                        {JSON.stringify(log.input_summary)}
                      </td>
                      <td className="max-w-xs truncate px-4 py-3 text-[11px] text-slate-600">
                        {String(log.safe_result_summary.message ?? JSON.stringify(log.safe_result_summary))}
                      </td>
                      <td className="px-4 py-3">
                        <span
                          className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold ${statusPill(log.status)}`}
                        >
                          {log.status}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-[11px] text-slate-500">
                        <Clock className="mr-1 inline h-3 w-3" />
                        {ms}ms
                      </td>
                      <td className="px-4 py-3 text-[11px] text-slate-500">
                        {new Date(log.started_at).toLocaleString()}
                      </td>
                    </tr>
                  )
                })
              )}
            </tbody>
          </table>
        </div>
      )}

      {/* VIEW 5: USER MANAGEMENT, STAFF INVITATIONS & UNIT ASSIGNMENT */}
      {view === 'residents' && (
        <div className="space-y-6">
          {/* Invite Security / Maintenance Staff */}
          <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <UserPlus className="h-4 w-4 text-indigo-600" />
                <div>
                  <h3 className="text-sm font-semibold text-slate-900">
                    Invite Security or Maintenance Staff
                  </h3>
                  <p className="text-[11px] text-slate-500">
                    Invited staff must verify their email, complete their profile, and receive Admin
                    approval before activation.
                  </p>
                </div>
              </div>
            </div>
            <form onSubmit={handleInviteStaff} className="grid gap-3 sm:grid-cols-5">
              <input
                type="email"
                required
                value={inviteEmail}
                onChange={(e) => setInviteEmail(e.target.value)}
                placeholder="staff@nestly.app"
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900"
              />
              <select
                value={inviteRole}
                onChange={(e) => setInviteRole(e.target.value as 'security' | 'maintenance')}
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900"
              >
                <option value="security">Security</option>
                <option value="maintenance">Maintenance</option>
              </select>
              <input
                type="text"
                value={inviteDisplayName}
                onChange={(e) => setInviteDisplayName(e.target.value)}
                placeholder="Full name (optional)"
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900"
              />
              <input
                type="text"
                value={inviteSkills}
                onChange={(e) => setInviteSkills(e.target.value)}
                disabled={inviteRole !== 'maintenance'}
                placeholder="Skills: plumbing, electrical"
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 disabled:bg-slate-50 disabled:text-slate-400"
              />
              <button
                type="submit"
                disabled={busyKey === 'invite-staff' || !inviteEmail.trim()}
                className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
              >
                <Mail className="h-3.5 w-3.5" />
                {busyKey === 'invite-staff' ? 'Sending...' : 'Send Staff Invite'}
              </button>
            </form>

            {invitations.length > 0 && (
              <div className="border-t border-slate-100 pt-4">
                <h4 className="mb-2 text-xs font-semibold text-slate-700">
                  Staff Invitations ({invitations.length})
                </h4>
                <div className="overflow-x-auto rounded-xl border border-slate-200">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold text-slate-600">
                      <tr>
                        <th className="px-3 py-2">Email</th>
                        <th className="px-3 py-2">Invited Role</th>
                        <th className="px-3 py-2">Name / Skills</th>
                        <th className="px-3 py-2">Status</th>
                        <th className="px-3 py-2">Invited</th>
                        <th className="px-3 py-2 text-right">Action</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {invitations.map((inv) => (
                        <tr key={inv.id}>
                          <td className="px-3 py-2 font-medium text-slate-900">{inv.email}</td>
                          <td className="px-3 py-2 capitalize text-slate-700">
                            {inv.invited_role}
                          </td>
                          <td className="px-3 py-2 text-slate-500">
                            {inv.display_name || '—'}
                            {inv.skills.length > 0 ? ` · ${inv.skills.join(', ')}` : ''}
                          </td>
                          <td className="px-3 py-2">
                            <span
                              className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold uppercase ${statusPill(inv.status)}`}
                            >
                              {inv.status}
                            </span>
                          </td>
                          <td className="px-3 py-2 text-slate-500">
                            {new Date(inv.created_at).toLocaleDateString()}
                          </td>
                          <td className="px-3 py-2 text-right">
                            {inv.status === 'invited' && (
                              <button
                                type="button"
                                disabled={busyKey === `revoke-${inv.id}`}
                                onClick={() => void handleRevokeInvitation(inv.id)}
                                className="inline-flex items-center gap-1 rounded-lg border border-rose-200 px-2.5 py-1 text-[11px] font-medium text-rose-700 hover:bg-rose-50 disabled:opacity-50"
                              >
                                <Trash2 className="h-3 w-3" />
                                Revoke
                              </button>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </section>

          {/* All Users Directory & Role / Status Controls */}
          <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <Users className="h-4 w-4 text-slate-700" />
                <h3 className="text-sm font-semibold text-slate-900">
                  Community Accounts &amp; Staff Approvals ({filteredUsers.length})
                </h3>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <select
                  aria-label="Filter by role"
                  value={roleFilter}
                  onChange={(e) => setRoleFilter(e.target.value as 'all' | UserRole)}
                  className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs text-slate-700"
                >
                  <option value="all">All Roles</option>
                  <option value="resident">Resident</option>
                  <option value="security">Security</option>
                  <option value="maintenance">Maintenance</option>
                  <option value="admin">Admin</option>
                </select>
                <select
                  aria-label="Filter by status"
                  value={statusFilter}
                  onChange={(e) => setStatusFilter(e.target.value as 'all' | AccountStatus)}
                  className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs text-slate-700"
                >
                  <option value="all">All Statuses</option>
                  <option value="pending">Pending</option>
                  <option value="active">Active</option>
                  <option value="rejected">Rejected</option>
                  <option value="suspended">Suspended</option>
                  <option value="deactivated">Deactivated</option>
                </select>
              </div>
            </div>

            <div className="overflow-x-auto rounded-xl border border-slate-200">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold text-slate-600">
                  <tr>
                    <th className="px-4 py-3">User</th>
                    <th className="px-4 py-3">Onboarding</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">Role Assignment</th>
                    <th className="px-4 py-3">Details</th>
                    <th className="px-4 py-3 text-right">Lifecycle Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {filteredUsers.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="px-4 py-6 text-center text-slate-500">
                        No users match the selected filters.
                      </td>
                    </tr>
                  ) : (
                    filteredUsers.map((u) => {
                      const isSelf = u.id === user.id
                      const draftRole = roleDrafts[u.id] ?? u.role
                      const canApprove =
                        u.status === 'pending' &&
                        (u.role === 'resident' || (u.email_verified && u.profile_completed))
                      return (
                        <tr key={u.id}>
                          <td className="px-4 py-3">
                            <p className="font-semibold text-slate-900">
                              {u.display_name}
                              {isSelf && (
                                <span className="ml-1.5 rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-600">
                                  You
                                </span>
                              )}
                            </p>
                            <p className="text-[11px] text-slate-500">{u.email || u.id}</p>
                            {u.phone && <p className="text-[11px] text-slate-400">{u.phone}</p>}
                          </td>
                          <td className="px-4 py-3">
                            <div className="flex flex-col gap-1">
                              <span
                                className={`inline-flex w-fit items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-medium ${
                                  u.email_verified
                                    ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
                                    : 'border-amber-200 bg-amber-50 text-amber-800'
                                }`}
                              >
                                {u.email_verified ? 'Email verified' : 'Email unverified'}
                              </span>
                              <span
                                className={`inline-flex w-fit items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-medium ${
                                  u.profile_completed
                                    ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
                                    : 'border-amber-200 bg-amber-50 text-amber-800'
                                }`}
                              >
                                {u.profile_completed ? 'Profile ready' : 'Profile incomplete'}
                              </span>
                            </div>
                          </td>
                          <td className="px-4 py-3">
                            <span
                              className={`rounded-full border px-2.5 py-0.5 text-[10px] font-semibold uppercase ${statusPill(u.status)}`}
                            >
                              {u.status}
                            </span>
                          </td>
                          <td className="px-4 py-3">
                            <div className="flex items-center gap-1.5">
                              <select
                                aria-label={`Role for ${u.display_name}`}
                                disabled={isSelf || busyKey === `role-${u.id}`}
                                value={draftRole}
                                onChange={(e) =>
                                  setRoleDrafts((prev) => ({
                                    ...prev,
                                    [u.id]: e.target.value as UserRole,
                                  }))
                                }
                                className="rounded-lg border border-slate-200 bg-white px-2 py-1 text-xs text-slate-800 disabled:bg-slate-50"
                              >
                                <option value="resident">Resident</option>
                                <option value="security">Security</option>
                                <option value="maintenance">Maintenance</option>
                                <option value="admin">Admin</option>
                              </select>
                              {draftRole !== u.role && !isSelf && (
                                <button
                                  type="button"
                                  disabled={busyKey === `role-${u.id}`}
                                  onClick={() => void handleRoleChange(u)}
                                  className="rounded-lg bg-slate-900 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
                                >
                                  Save
                                </button>
                              )}
                            </div>
                          </td>
                          <td className="px-4 py-3">
                            {u.role === 'resident' ? (
                              u.apartments.length === 0 ? (
                                <span className="rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-[10px] font-semibold text-amber-800">
                                  No unit linked
                                </span>
                              ) : (
                                <div className="flex flex-wrap gap-1">
                                  {u.apartments.map((apt) => (
                                    <span
                                      key={apt.id}
                                      className="rounded-full border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[10px] font-semibold text-emerald-800"
                                    >
                                      Block {apt.block} · {apt.unit_number} ({apt.relationship})
                                    </span>
                                  ))}
                                </div>
                              )
                            ) : u.skills.length > 0 ? (
                              <span className="text-[11px] text-slate-600">
                                Skills: {u.skills.join(', ')}
                              </span>
                            ) : (
                              <span className="text-[11px] text-slate-400">
                                Joined {new Date(u.created_at).toLocaleDateString()}
                              </span>
                            )}
                          </td>
                          <td className="px-4 py-3 text-right">
                            {isSelf ? (
                              <span className="text-[11px] text-slate-400">Current Admin</span>
                            ) : (
                              <div className="flex flex-wrap justify-end gap-1.5">
                                {u.status === 'pending' && (
                                  <>
                                    <button
                                      type="button"
                                      disabled={!canApprove || busyKey === `status-${u.id}`}
                                      title={
                                        canApprove
                                          ? 'Approve staff onboarding and activate account'
                                          : 'User must verify email and complete profile before approval'
                                      }
                                      onClick={() => void handleStatusAction(u, 'active')}
                                      className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-emerald-700 disabled:cursor-not-allowed disabled:opacity-45"
                                    >
                                      <UserCheck className="h-3 w-3" />
                                      Approve
                                    </button>
                                    <button
                                      type="button"
                                      disabled={busyKey === `status-${u.id}`}
                                      onClick={() => void handleStatusAction(u, 'rejected')}
                                      className="rounded-lg border border-rose-200 px-2.5 py-1 text-[11px] font-medium text-rose-700 hover:bg-rose-50 disabled:opacity-50"
                                    >
                                      Reject
                                    </button>
                                  </>
                                )}
                                {u.status === 'active' && (
                                  <>
                                    <button
                                      type="button"
                                      disabled={busyKey === `status-${u.id}`}
                                      onClick={() => void handleStatusAction(u, 'suspended')}
                                      className="inline-flex items-center gap-1 rounded-lg border border-amber-200 px-2.5 py-1 text-[11px] font-medium text-amber-800 hover:bg-amber-50 disabled:opacity-50"
                                    >
                                      <Ban className="h-3 w-3" />
                                      Suspend
                                    </button>
                                    <button
                                      type="button"
                                      disabled={busyKey === `status-${u.id}`}
                                      onClick={() => void handleStatusAction(u, 'deactivated')}
                                      className="rounded-lg border border-slate-200 px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                                    >
                                      Deactivate
                                    </button>
                                  </>
                                )}
                                {(u.status === 'suspended' ||
                                  u.status === 'deactivated' ||
                                  u.status === 'rejected') && (
                                  <button
                                    type="button"
                                    disabled={busyKey === `status-${u.id}`}
                                    onClick={() => void handleStatusAction(u, 'active')}
                                    className="inline-flex items-center gap-1 rounded-lg bg-slate-900 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
                                  >
                                    <UserCheck className="h-3 w-3" />
                                    Reactivate
                                  </button>
                                )}
                              </div>
                            )}
                          </td>
                        </tr>
                      )
                    })
                  )}
                </tbody>
              </table>
            </div>
          </section>

          {/* Preserve Resident Apartment Unit Assignment */}
          <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="flex items-center gap-2">
              <Building2 className="h-4 w-4 text-indigo-600" />
              <h3 className="text-sm font-semibold text-slate-900">
                Assign Apartment Unit to Resident
              </h3>
            </div>
            <form onSubmit={handleAssignResidentUnit} className="grid gap-3 sm:grid-cols-4">
              <select
                value={assignResidentId}
                onChange={(e) => setAssignResidentId(e.target.value)}
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900"
              >
                {residents.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.display_name} ({r.apartments.length} unit{r.apartments.length === 1 ? '' : 's'})
                  </option>
                ))}
              </select>
              <select
                value={assignApartmentId}
                onChange={(e) => setAssignApartmentId(e.target.value)}
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900"
              >
                {allApartments.map((a) => (
                  <option key={a.id} value={a.id}>
                    Block {a.block} · Unit {a.unit_number} ({a.status})
                  </option>
                ))}
              </select>
              <select
                value={assignRel}
                onChange={(e) =>
                  setAssignRel(e.target.value as 'owner' | 'tenant' | 'family')
                }
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900"
              >
                <option value="owner">Owner</option>
                <option value="tenant">Tenant</option>
                <option value="family">Family</option>
              </select>
              <button
                type="submit"
                disabled={busyKey === 'assign-unit' || !assignResidentId || !assignApartmentId}
                className="rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
              >
                {busyKey === 'assign-unit' ? 'Assigning...' : 'Assign Unit'}
              </button>
            </form>
          </section>
        </div>
      )}
    </div>
  )
}
