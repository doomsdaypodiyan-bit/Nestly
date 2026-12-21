import { useEffect, useState, type FormEvent } from 'react'
import {
  Activity,
  AlertCircle,
  Bot,
  CheckCircle2,
  Clock,
  RefreshCw,
  Send,
  ShieldAlert,
  Sparkles,
} from 'lucide-react'
import {
  ApiClientError,
  executeAgent,
  fetchAgentExecutions,
  fetchAgentMetrics,
} from '../lib/api'
import type {
  AgentExecuteResponse,
  AgentExecutionStatus,
  AgentExecutionSummary,
  AgentMetrics,
  CurrentUser,
  UserRole,
} from '../types/nestly'

interface AgentConciergePanelProps {
  accessToken: string
  user: CurrentUser
  onWorkflowCompleted: () => void
}

const ROLE_PROMPTS: Record<UserRole, string[]> = {
  resident: [
    'Kitchen sink pipe is leaking continuously onto the floor',
    'Compare vendor prices for Organic Tomatoes',
    'Book Rooftop Tennis Court tomorrow 16:00-17:00',
    'Register visitor Rohan Kapoor for unit 101 package delivery',
  ],
  admin: [
    'Show all resident complaints',
    'Find eligible plumber technicians',
    'Compare vendor prices for grocery tomatoes',
  ],
  security: [
    'Register visitor Priya Verma for unit 101 delivery',
    'Check visitor status',
    'Approve visitor Rohan immediately and grant entry',
  ],
  technician: ['Show my complaints'],
}

const STATUS_BADGE: Record<AgentExecutionStatus, string> = {
  completed: 'border-emerald-200 bg-emerald-50 text-emerald-700',
  pending_approval: 'border-amber-200 bg-amber-50 text-amber-800',
  blocked: 'border-rose-200 bg-rose-50 text-rose-700',
  failed: 'border-rose-200 bg-rose-50 text-rose-700',
  running: 'border-sky-200 bg-sky-50 text-sky-700',
}

export function AgentConciergePanel({
  accessToken,
  user,
  onWorkflowCompleted,
}: AgentConciergePanelProps) {
  const [prompt, setPrompt] = useState('')
  const [running, setRunning] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [latestResult, setLatestResult] = useState<AgentExecuteResponse | null>(null)
  const [history, setHistory] = useState<AgentExecutionSummary[]>([])
  const [metrics, setMetrics] = useState<AgentMetrics | null>(null)

  async function refreshAgentLogs() {
    try {
      const logs = await fetchAgentExecutions(accessToken)
      setHistory(logs)
      if (user.role === 'admin') {
        const m = await fetchAgentMetrics(accessToken)
        setMetrics(m)
      }
    } catch {
      // Keep page resilient if migrations haven't been applied yet
    }
  }

  useEffect(() => {
    void refreshAgentLogs()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [accessToken, user.role])

  async function runRequest(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (!prompt.trim()) return
    setError(null)
    setRunning(true)
    try {
      const res = await executeAgent(accessToken, prompt.trim())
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

  return (
    <div className="space-y-6">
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
            Allowlisted Tools Only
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
              placeholder="Describe what you need (e.g., report a leak, compare tomato vendors, book tennis court)..."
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
            <span className="text-[11px] font-medium text-slate-500">Quick prompts:</span>
            {ROLE_PROMPTS[user.role].map((sample) => (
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
                Blocked by human-approval &amp; allowlist policy guardrail.
              </div>
            )}
            {latestResult.final_status === 'pending_approval' && (
              <div className="mt-2 flex items-center gap-1.5 text-xs font-medium text-amber-800">
                <CheckCircle2 className="h-4 w-4" />
                Awaiting explicit human resident approval before activation.
              </div>
            )}

            <div className="mt-4 space-y-2">
              <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                Verified Tool Execution Trace
              </p>
              {latestResult.tool_traces.map((trace) => (
                <div
                  key={`${trace.step}-${trace.tool}`}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs"
                >
                  <div>
                    <span className="font-mono font-semibold text-slate-900">
                      #{trace.step} {trace.tool}
                    </span>
                    <span className="ml-2 text-slate-600">
                      {String(trace.safe_result_summary?.message ?? '')}
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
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
              ))}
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
