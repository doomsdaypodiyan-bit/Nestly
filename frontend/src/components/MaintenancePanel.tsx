import { useEffect, useState, type FormEvent } from 'react'
import { AlertCircle, CheckCircle2, RefreshCw, Wrench } from 'lucide-react'
import {
  ApiClientError,
  assignWorkOrder,
  fetchEligibleTechnicians,
  updateWorkOrderStatus,
} from '../lib/api'
import type {
  Complaint,
  CurrentUser,
  EligibleTechnician,
  Technician,
  WorkOrder,
  WorkOrderStatus,
} from '../types/nestly'

interface MaintenancePanelProps {
  accessToken: string
  user: CurrentUser
  complaints: Complaint[]
  technicians: Technician[]
  workOrders: WorkOrder[]
  loading: boolean
  error: string | null
  onRefresh: () => void
}

export function MaintenancePanel({
  accessToken,
  user,
  complaints,
  technicians,
  workOrders,
  loading,
  error,
  onRefresh,
}: MaintenancePanelProps) {
  const [complaintId, setComplaintId] = useState(complaints[0]?.id ?? '')
  const [technicianId, setTechnicianId] = useState(technicians[0]?.id ?? '')
  const [eligibleTechs, setEligibleTechs] = useState<EligibleTechnician[]>([])
  const [notesByOrder, setNotesByOrder] = useState<Record<string, string>>({})
  const [busyId, setBusyId] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [feedback, setFeedback] = useState<{ type: 'ok' | 'err'; msg: string } | null>(null)

  const assignableComplaints = complaints.filter((c) => c.status === 'submitted' || c.status === 'triaged')
  const selectedComplaintId = complaintId || assignableComplaints[0]?.id || ''
  const selectedComplaint = assignableComplaints.find((c) => c.id === selectedComplaintId)
  const selectedTechId = technicianId || eligibleTechs[0]?.technician.id || technicians[0]?.id || ''

  useEffect(() => {
    if (user.role !== 'admin') return
    void fetchEligibleTechnicians(accessToken, selectedComplaint?.category)
      .then(setEligibleTechs)
      .catch(() => setEligibleTechs([]))
  }, [accessToken, user.role, selectedComplaint?.category, workOrders])

  async function handleAssign(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    setFeedback(null)
    if (!selectedComplaintId || !selectedTechId) {
      setFeedback({ type: 'err', msg: 'Select an unassigned complaint and a technician.' })
      return
    }
    setSubmitting(true)
    try {
      await assignWorkOrder(accessToken, selectedComplaintId, selectedTechId)
      setFeedback({ type: 'ok', msg: 'Technician assigned and work order created.' })
      onRefresh()
    } catch (err) {
      setFeedback({
        type: 'err',
        msg: err instanceof ApiClientError ? err.message : 'Failed to assign work order.',
      })
    } finally {
      setSubmitting(false)
    }
  }

  async function handleProgress(workOrderId: string, nextStatus: WorkOrderStatus) {
    setFeedback(null)
    setBusyId(workOrderId)
    try {
      await updateWorkOrderStatus(accessToken, workOrderId, nextStatus, notesByOrder[workOrderId])
      setFeedback({ type: 'ok', msg: `Work order updated to ${nextStatus}.` })
      onRefresh()
    } catch (err) {
      setFeedback({
        type: 'err',
        msg: err instanceof ApiClientError ? err.message : 'Failed to update work order.',
      })
    } finally {
      setBusyId(null)
    }
  }

  return (
    <div className="space-y-6">
      {feedback && (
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

      {user.role === 'admin' && (
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-base font-semibold text-slate-900">Dispatch technician</h2>
          <p className="mt-1 text-xs text-slate-500">
            Assign an active technician to an open complaint.
          </p>

          <form onSubmit={handleAssign} className="mt-4 grid gap-4 sm:grid-cols-3">
            <div className="sm:col-span-2">
              <label className="block text-xs font-medium text-slate-700">Open complaint</label>
              <select
                value={selectedComplaintId}
                onChange={(e) => setComplaintId(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                {assignableComplaints.length === 0 ? (
                  <option value="">No open submitted complaints</option>
                ) : (
                  assignableComplaints.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.apartment_label ?? 'Unit'} · {c.category} — {c.description.slice(0, 48)}
                    </option>
                  ))
                )}
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700">Technician (skill &amp; workload ranked)</label>
              <select
                value={selectedTechId}
                onChange={(e) => setTechnicianId(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                {eligibleTechs.length > 0
                  ? eligibleTechs.map((item) => (
                      <option key={item.technician.id} value={item.technician.id}>
                        {item.technician.display_name} · {item.skill_match ? 'Skill Match' : 'General'} · Active: {item.active_workload}
                      </option>
                    ))
                  : technicians.map((t) => (
                      <option key={t.id} value={t.id}>
                        {t.display_name} ({t.skills.join(', ') || 'general'})
                      </option>
                    ))}
              </select>
            </div>

            <div className="flex justify-end sm:col-span-3">
              <button
                type="submit"
                disabled={submitting || assignableComplaints.length === 0 || technicians.length === 0}
                className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
              >
                {submitting ? 'Assigning...' : 'Assign work order'}
              </button>
            </div>
          </form>
        </section>
      )}

      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              {user.role === 'admin' ? 'All work orders' : 'Assigned work orders'}
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">
              Status transitions are validated in FastAPI (`assigned → in_progress → resolved → closed`).
            </p>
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

        {workOrders.length === 0 ? (
          <div className="mt-6 rounded-xl border border-dashed border-slate-200 bg-slate-50 p-8 text-center">
            <Wrench className="mx-auto h-7 w-7 text-slate-400" />
            <p className="mt-2 text-sm font-medium text-slate-700">No work orders assigned yet</p>
          </div>
        ) : (
          <ul className="mt-5 space-y-3">
            {workOrders.map((wo) => (
              <li key={wo.id} className="rounded-xl border border-slate-200 p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <p className="text-sm font-semibold text-slate-900">
                      {wo.apartment_label ?? 'Unit'} · {wo.complaint_category ?? 'Maintenance'}
                    </p>
                    <p className="text-xs text-slate-600">{wo.complaint_description}</p>
                    <p className="mt-1 text-xs text-slate-400">
                      Assigned to: {wo.technician_name ?? wo.technician_id}
                    </p>
                  </div>
                  <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-xs font-medium capitalize text-slate-700">
                    {wo.status.replace('_', ' ')}
                  </span>
                </div>

                {wo.resolution_note && (
                  <p className="mt-2 rounded bg-emerald-50 px-2.5 py-1.5 text-xs text-emerald-800">
                    Resolution note: {wo.resolution_note}
                  </p>
                )}

                {(wo.status === 'assigned' || wo.status === 'in_progress' || (user.role === 'admin' && wo.status === 'resolved')) && (
                  <div className="mt-3 flex flex-wrap items-center gap-2">
                    {wo.status === 'in_progress' && (
                      <input
                        type="text"
                        placeholder="Resolution note..."
                        value={notesByOrder[wo.id] ?? ''}
                        onChange={(e) =>
                          setNotesByOrder((prev) => ({ ...prev, [wo.id]: e.target.value }))
                        }
                        className="flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
                      />
                    )}
                    {wo.status === 'assigned' && (
                      <button
                        type="button"
                        disabled={busyId === wo.id}
                        onClick={() => void handleProgress(wo.id, 'in_progress')}
                        className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white"
                      >
                        Start work
                      </button>
                    )}
                    {wo.status === 'in_progress' && (
                      <button
                        type="button"
                        disabled={busyId === wo.id}
                        onClick={() => void handleProgress(wo.id, 'resolved')}
                        className="rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white"
                      >
                        Mark resolved
                      </button>
                    )}
                    {user.role === 'admin' && wo.status === 'resolved' && (
                      <button
                        type="button"
                        disabled={busyId === wo.id}
                        onClick={() => void handleProgress(wo.id, 'closed')}
                        className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white"
                      >
                        Confirm &amp; close
                      </button>
                    )}
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}
