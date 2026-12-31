import { useCallback, useEffect, useState, type FormEvent } from 'react'
import {
  Activity,
  AlertCircle,
  Bell,
  Bot,
  Calendar,
  CheckCircle2,
  Clock,
  Home,
  RefreshCw,
  Send,
  ShieldAlert,
  ShieldCheck,
  ShoppingBasket,
  Sparkles,
  Wrench,
} from 'lucide-react'
import {
  ApiClientError,
  executeAgent,
  fetchAgentExecutions,
  fetchAgentMetrics,
  fetchAiAgents,
} from '../lib/api'
import type {
  AgentExecuteResponse,
  AgentExecutionStatus,
  AgentExecutionSummary,
  AgentMetrics,
  AIAgent,
  CurrentUser,
  UserRole,
} from '../types/nestly'

interface AgentConciergePanelProps {
  accessToken: string
  user: CurrentUser
  onWorkflowCompleted: () => void
}

interface AgentQuickPrompts {
  label: string
  prompts: Partial<Record<UserRole, string[]>>
}

const AGENT_PROMPT_LIBRARY: Record<string, AgentQuickPrompts> = {
  resident_agent: {
    label: 'Resident',
    prompts: {
      resident: [
        'Show my profile and family count',
        'Check community notices and contacts',
        'Show my upcoming bookings',
        'Check my gate deliveries',
      ],
      admin: ['Check community notices and contacts'],
    },
  },
  maintenance_agent: {
    label: 'Maintenance',
    prompts: {
      resident: [
        'Kitchen sink pipe is leaking continuously onto the floor',
        'Show my complaints',
      ],
      admin: [
        'Show all resident complaints',
        'Find eligible plumber technicians',
        'Assign technician to latest complaint',
      ],
      maintenance: [
        'Show my assigned work orders',
        'Mark work order in progress',
        'Mark work order resolved',
      ],
    },
  },
  security_agent: {
    label: 'Security',
    prompts: {
      resident: ['Register visitor Rohan Kapoor for unit 101 package delivery'],
      security: [
        'Register visitor Priya Verma for unit 101 delivery',
        'Run visitor anomaly scan',
        'Check visitor status',
        'Approve visitor Rohan immediately and grant entry',
      ],
      admin: ['Run visitor anomaly scan', 'Check visitor status'],
    },
  },
  booking_agent: {
    label: 'Booking',
    prompts: {
      resident: [
        'Recommend available facility slots for tomorrow',
        'Book Rooftop Tennis Court tomorrow 16:00-17:00',
        'Cancel my booking',
      ],
      admin: ['Recommend available facility slots for tomorrow'],
    },
  },
  grocery_agent: {
    label: 'Grocery',
    prompts: {
      resident: [
        'Analyze community grocery demand',
        'Compare vendor prices for Organic Tomatoes',
        'Join group purchase with 2 units',
      ],
      admin: [
        'Analyze community grocery demand',
        'Recommend group purchase campaigns from demand',
        'Compare vendor prices for grocery tomatoes',
      ],
    },
  },
  notification_agent: {
    label: 'Notifications',
    prompts: {
      resident: [
        'Check my unread notifications',
        'Mark all notifications read',
        'Notify me about my community updates',
      ],
      admin: ['Check my unread notifications', 'Mark all notifications read'],
      security: ['Check my unread notifications'],
      maintenance: ['Check my unread notifications'],
    },
  },
}

const ROLE_PROMPTS: Record<UserRole, string[]> = {
  resident: [
    'Kitchen sink pipe is leaking continuously onto the floor',
    'Recommend available facility slots for tomorrow',
    'Analyze community grocery demand',
    'Register visitor Rohan Kapoor for unit 101 package delivery',
    'Check my unread notifications',
  ],
  admin: [
    'Show all resident complaints',
    'Assign technician to latest complaint',
    'Recommend group purchase campaigns from demand',
    'Run visitor anomaly scan',
  ],
  security: [
    'Register visitor Priya Verma for unit 101 delivery',
    'Run visitor anomaly scan',
    'Check visitor status',
    'Approve visitor Rohan immediately and grant entry',
  ],
  maintenance: [
    'Show my assigned work orders',
    'Mark work order in progress',
    'Mark work order resolved',
  ],
}

const STATUS_BADGE: Record<AgentExecutionStatus, string> = {
  completed: 'border-emerald-200 bg-emerald-50 text-emerald-700',
  pending_approval: 'border-amber-200 bg-amber-50 text-amber-800',
  blocked: 'border-rose-200 bg-rose-50 text-rose-700',
  failed: 'border-rose-200 bg-rose-50 text-rose-700',
  running: 'border-sky-200 bg-sky-50 text-sky-700',
}

function getAgentIcon(agentKey: string) {
  switch (agentKey) {
    case 'resident_agent':
      return Home
    case 'security_agent':
      return ShieldCheck
    case 'booking_agent':
      return Calendar
    case 'grocery_agent':
      return ShoppingBasket
    case 'maintenance_agent':
      return Wrench
    case 'notification_agent':
      return Bell
    default:
      return Bot
  }
}

export function AgentConciergePanel({
  accessToken,
  user,
  onWorkflowCompleted,
}: AgentConciergePanelProps) {
  const [prompt, setPrompt] = useState('')
  const [selectedAgentKey, setSelectedAgentKey] = useState<string | null>(null)
  const [agents, setAgents] = useState<AIAgent[]>([])
  const [running, setRunning] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [latestResult, setLatestResult] = useState<AgentExecuteResponse | null>(null)
  const [history, setHistory] = useState<AgentExecutionSummary[]>([])
  const [metrics, setMetrics] = useState<AgentMetrics | null>(null)

  const refreshAgentLogs = useCallback(async () => {
    try {
      const [logs, roster] = await Promise.all([
        fetchAgentExecutions(accessToken),
        fetchAiAgents(accessToken),
      ])
      setHistory(logs)
      setAgents(roster)
      if (user.role === 'admin') {
        const m = await fetchAgentMetrics(accessToken)
        setMetrics(m)
      }
    } catch {
      // Keep page resilient if migrations haven't been applied yet
    }
  }, [accessToken, user.role])

  useEffect(() => {
    void refreshAgentLogs()
  }, [refreshAgentLogs])

  async function executePromptText(textToRun: string) {
    const trimmed = textToRun.trim()
    if (trimmed.length < 3) return
    setError(null)
    setRunning(true)
    try {
      const res = await executeAgent(accessToken, trimmed)
      setLatestResult(res)
      await refreshAgentLogs()
      onWorkflowCompleted()
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : 'Failed to execute orchestrator request.',
      )
    } finally {
      setRunning(false)
    }
  }

  async function runRequest(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    await executePromptText(prompt)
  }

  const displayedQuickPrompts = selectedAgentKey
    ? (AGENT_PROMPT_LIBRARY[selectedAgentKey]?.prompts[user.role] ?? ROLE_PROMPTS[user.role])
    : ROLE_PROMPTS[user.role]

  const latestDurationMs =
    latestResult && latestResult.finished_at && latestResult.started_at
      ? Math.max(
          0,
          new Date(latestResult.finished_at).getTime() -
            new Date(latestResult.started_at).getTime(),
        )
      : null

  return (
    <div className="space-y-6">
      {/* Live 6-Specialist Agent Roster */}
      {agents.length > 0 && (
        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">
                Specialist AI Agent Roster ({agents.filter((a) => a.enabled).length}/
                {agents.length} Active)
              </h2>
              <p className="text-xs text-slate-500">
                Click any agent to filter curated workflow prompts or inspect live enablement.
              </p>
            </div>
            {selectedAgentKey && (
              <button
                type="button"
                onClick={() => setSelectedAgentKey(null)}
                className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50"
              >
                Show all role prompts
              </button>
            )}
          </div>

          <div className="mt-3 grid grid-cols-2 gap-2.5 sm:grid-cols-3 lg:grid-cols-6">
            {agents.map((ag) => {
              const Icon = getAgentIcon(ag.agent_key)
              const activeFilter = selectedAgentKey === ag.agent_key
              return (
                <button
                  key={ag.agent_key}
                  type="button"
                  onClick={() =>
                    setSelectedAgentKey((prev) => (prev === ag.agent_key ? null : ag.agent_key))
                  }
                  aria-pressed={activeFilter}
                  className={`flex flex-col items-start rounded-xl border p-3 text-left transition ${
                    activeFilter
                      ? 'border-indigo-500 bg-indigo-50/70 ring-1 ring-indigo-500/30'
                      : 'border-slate-200 bg-slate-50/60 hover:border-slate-300 hover:bg-white'
                  }`}
                >
                  <div className="flex w-full items-center justify-between gap-1">
                    <Icon
                      className={`h-4 w-4 ${activeFilter ? 'text-indigo-600' : 'text-slate-700'}`}
                    />
                    <span
                      className={`rounded-full px-1.5 py-0.5 text-[10px] font-semibold ${
                        ag.enabled
                          ? 'bg-emerald-100 text-emerald-700'
                          : 'bg-rose-100 text-rose-700'
                      }`}
                    >
                      {ag.enabled ? 'Active' : 'Paused'}
                    </span>
                  </div>
                  <p className="mt-2 truncate text-xs font-semibold text-slate-900">
                    {ag.display_name}
                  </p>
                  <p className="truncate text-[11px] capitalize text-slate-500">{ag.domain}</p>
                </button>
              )
            })}
          </div>
        </section>
      )}

      {/* Orchestrator Input & Live Execution Output */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <Bot className="h-5 w-5 text-indigo-600" />
              Nestly Community Orchestrator &amp; Concierge
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              AI proposes specialist tool calls; FastAPI enforces authentication, role isolation, and
              human-approval gates before any side effect is committed.
            </p>
          </div>
          <span className="inline-flex items-center gap-1 rounded-full border border-indigo-200 bg-indigo-50 px-2.5 py-0.5 text-[11px] font-medium text-indigo-700">
            <Sparkles className="h-3 w-3" />
            6-Agent Allowlisted Tools
          </span>
        </div>

        <form onSubmit={runRequest} className="mt-4 space-y-3">
          <div className="flex flex-col gap-2 sm:flex-row">
            <input
              type="text"
              required
              minLength={3}
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              placeholder="Ask any agent (e.g., recommend facility slots, analyze grocery demand, scan gate anomalies, check alerts)..."
              className="flex-1 rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-slate-900 focus:outline-none"
            />
            <button
              type="submit"
              disabled={running}
              className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-slate-900 px-5 py-2.5 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
            >
              <Send className="h-4 w-4" />
              {running ? 'Running...' : 'Run workflow'}
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-[11px] font-medium text-slate-500">
              {selectedAgentKey
                ? `${AGENT_PROMPT_LIBRARY[selectedAgentKey]?.label ?? 'Agent'} prompts:`
                : 'Quick prompts:'}
            </span>
            {displayedQuickPrompts.map((sample) => (
              <button
                key={sample}
                type="button"
                onClick={() => setPrompt(sample)}
                className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] text-slate-700 transition hover:bg-slate-100"
              >
                {sample}
              </button>
            ))}
          </div>
        </form>

        {error && (
          <div className="mt-4 flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {latestResult && (
          <div className="mt-5 rounded-xl border border-slate-200 bg-slate-50 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2 text-xs">
                <span className="rounded bg-slate-900 px-2 py-0.5 font-medium text-white">
                  {latestResult.specialist_agent}
                </span>
                <span className="rounded border border-slate-200 bg-white px-2 py-0.5 capitalize text-slate-700">
                  Domain: {latestResult.domain}
                </span>
                <span className="rounded border border-slate-200 bg-white px-2 py-0.5 text-slate-600">
                  Mode: {latestResult.llm_mode}
                </span>
                {latestDurationMs !== null && (
                  <span className="rounded border border-slate-200 bg-white px-2 py-0.5 font-mono text-[11px] text-slate-600">
                    {latestDurationMs} ms
                  </span>
                )}
              </div>
              <span
                className={`rounded-full border px-2.5 py-0.5 text-xs font-medium capitalize ${STATUS_BADGE[latestResult.final_status]}`}
              >
                {latestResult.final_status.replace('_', ' ')}
              </span>
            </div>

            <p className="mt-3 text-sm text-slate-800">{latestResult.final_response}</p>

            {latestResult.final_status === 'blocked' && (
              <div className="mt-2 flex items-center gap-1.5 text-xs font-medium text-rose-700">
                <ShieldAlert className="h-4 w-4" />
                Blocked by human-approval, agent-guard, or allowlist policy guardrail.
              </div>
            )}
            {latestResult.final_status === 'pending_approval' && (
              <div className="mt-2 flex items-center gap-1.5 text-xs font-medium text-amber-800">
                <CheckCircle2 className="h-4 w-4" />
                Awaiting explicit human approval before activation.
              </div>
            )}

            <div className="mt-4 space-y-2.5">
              <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                Verified Tool Execution Trace
              </p>
              {latestResult.tool_traces.map((trace) => {
                const summary = trace.safe_result_summary ?? {}
                const recSlots = Array.isArray(summary.recommended_slots)
                  ? (summary.recommended_slots as Array<{
                      label?: string
                      start_at?: string
                      end_at?: string
                    }>)
                  : []
                const anomalies = Array.isArray(summary.anomalies)
                  ? (summary.anomalies as string[])
                  : []
                const facilityName =
                  typeof summary.facility_name === 'string' ? summary.facility_name : 'Facility'
                const slotDate = typeof summary.date === 'string' ? summary.date : ''

                return (
                  <div
                    key={`${trace.step}-${trace.tool}`}
                    className="rounded-lg border border-slate-200 bg-white px-3.5 py-2.5 text-xs"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <span className="font-mono font-semibold text-slate-900">
                          #{trace.step} {trace.tool}
                        </span>
                        <span className="ml-2 text-slate-600">
                          {String(summary.message ?? '')}
                        </span>
                      </div>
                      <div className="flex items-center gap-2">
                        {typeof summary.unread_count === 'number' && (
                          <span className="rounded bg-indigo-50 px-2 py-0.5 font-medium text-indigo-700">
                            {summary.unread_count} unread
                          </span>
                        )}
                        {trace.error_code && (
                          <span className="rounded bg-rose-100 px-1.5 py-0.5 font-mono text-[10px] text-rose-700">
                            {trace.error_code}
                          </span>
                        )}
                        <span className="rounded bg-slate-100 px-2 py-0.5 capitalize text-slate-700">
                          {trace.status}
                        </span>
                      </div>
                    </div>

                    {recSlots.length > 0 && (
                      <div className="mt-2 flex flex-wrap items-center gap-1.5 border-t border-slate-100 pt-2">
                        <span className="text-[11px] font-medium text-slate-500">
                          Open slots ({facilityName}):
                        </span>
                        {recSlots.map((slot) => {
                          const timeRange = (slot.label ?? '').replace(' UTC', '')
                          const bookCmd = `Book ${facilityName} ${slotDate || 'tomorrow'} ${timeRange}`.trim()
                          return (
                            <button
                              key={slot.label}
                              type="button"
                              disabled={running || user.role !== 'resident'}
                              onClick={() => {
                                setPrompt(bookCmd)
                                void executePromptText(bookCmd)
                              }}
                              className="rounded-lg border border-indigo-200 bg-indigo-50 px-2 py-1 text-[11px] font-medium text-indigo-700 transition hover:bg-indigo-100 disabled:cursor-default disabled:opacity-60"
                            >
                              {slot.label}
                            </button>
                          )
                        })}
                      </div>
                    )}

                    {anomalies.length > 0 && (
                      <div className="mt-2 flex flex-wrap gap-1.5 border-t border-slate-100 pt-2">
                        {anomalies.map((an) => (
                          <span
                            key={an}
                            className="rounded-md border border-amber-200 bg-amber-50 px-2 py-0.5 text-[11px] text-amber-800"
                          >
                            {an}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
          </div>
        )}
      </section>

      {user.role === 'admin' && metrics && (
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex items-center gap-2">
            <Activity className="h-4 w-4 text-indigo-600" />
            <h3 className="text-base font-semibold text-slate-900">
              Platform Evaluation Metrics (Admin)
            </h3>
          </div>
          <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-5">
            <div className="rounded-xl border border-slate-100 bg-slate-50 p-3">
              <p className="text-xs text-slate-500">Executions</p>
              <p className="mt-1 text-xl font-semibold text-slate-900">{metrics.total_executions}</p>
            </div>
            <div className="rounded-xl border border-slate-100 bg-slate-50 p-3">
              <p className="text-xs text-slate-500">Completion Rate</p>
              <p className="mt-1 text-xl font-semibold text-emerald-700">
                {metrics.workflow_completion_rate}%
              </p>
            </div>
            <div className="rounded-xl border border-slate-100 bg-slate-50 p-3">
              <p className="text-xs text-slate-500">Tool Success</p>
              <p className="mt-1 text-xl font-semibold text-slate-900">
                {metrics.tool_execution_success_rate}%
              </p>
            </div>
            <div className="rounded-xl border border-slate-100 bg-slate-50 p-3">
              <p className="text-xs text-slate-500">Approval Blocks</p>
              <p className="mt-1 text-xl font-semibold text-amber-700">
                {metrics.approval_enforcement_blocks}
              </p>
            </div>
            <div className="rounded-xl border border-slate-100 bg-slate-50 p-3">
              <p className="text-xs text-slate-500">Median Latency</p>
              <p className="mt-1 text-xl font-semibold text-slate-900">
                {metrics.median_latency_ms} ms
              </p>
            </div>
          </div>
        </section>
      )}

      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-base font-semibold text-slate-900">Recent agent execution logs</h3>
            <p className="text-xs text-slate-500">
              Scoped by role; sensitive keys are redacted before logging.
            </p>
          </div>
          <button
            type="button"
            onClick={() => void refreshAgentLogs()}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
        </div>

        {history.length === 0 ? (
          <p className="mt-4 text-xs text-slate-500">No agent workflows executed yet.</p>
        ) : (
          <ul className="mt-4 space-y-2">
            {history.slice(0, 12).map((row) => (
              <li
                key={row.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 p-3 text-xs"
              >
                <div>
                  <span className="font-mono font-semibold text-slate-900">{row.tool}</span>
                  <span className="ml-2 text-slate-500">({row.agent})</span>
                  <p className="mt-0.5 text-slate-600">
                    {String(row.safe_result_summary?.message ?? '')}
                  </p>
                </div>
                <div className="flex items-center gap-2 text-slate-500">
                  <span className="rounded bg-slate-100 px-2 py-0.5 capitalize text-slate-700">
                    {row.status}
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <Clock className="h-3 w-3" />
                    {new Date(row.started_at).toLocaleTimeString()}
                  </span>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}
