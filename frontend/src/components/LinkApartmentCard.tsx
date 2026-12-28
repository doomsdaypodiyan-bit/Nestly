import { useEffect, useState, type FormEvent } from 'react'
import { AlertCircle, Building2, CheckCircle2, Loader2 } from 'lucide-react'
import {
  ApiClientError,
  fetchAvailableApartments,
  linkOwnApartment,
} from '../lib/api'
import type { ApartmentRecord, CurrentUser } from '../types/nestly'

interface LinkApartmentCardProps {
  accessToken: string
  onLinked: (updated: CurrentUser) => void
  compact?: boolean
}

export function LinkApartmentCard({
  accessToken,
  onLinked,
  compact = false,
}: LinkApartmentCardProps) {
  const [available, setAvailable] = useState<ApartmentRecord[]>([])
  const [loading, setLoading] = useState(true)
  const [selectedId, setSelectedId] = useState('')
  const [relationship, setRelationship] = useState<'owner' | 'tenant' | 'family'>('owner')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    setLoading(true)
    setError(null)
    void fetchAvailableApartments(accessToken)
      .then((items) => {
        if (!active) return
        setAvailable(items)
        if (items[0]) {
          setSelectedId(items[0].id)
        }
      })
      .catch((err) => {
        if (!active) return
        setError(
          err instanceof ApiClientError
            ? err.message
            : 'Unable to load available apartments.',
        )
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [accessToken])

  async function handleLink(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (!selectedId) return
    setError(null)
    setSubmitting(true)
    try {
      const updated = await linkOwnApartment(accessToken, {
        apartment_id: selectedId,
        relationship,
      })
      onLinked(updated)
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : 'Failed to link apartment unit.',
      )
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div
      className={`rounded-xl border border-amber-200 bg-amber-50/80 text-xs text-amber-950 ${
        compact ? 'p-3.5' : 'mt-4 p-4'
      }`}
    >
      <div className="flex items-start gap-2">
        <Building2 className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
        <div className="min-w-0 flex-1">
          <p className="font-semibold text-amber-950">
            No active apartment is linked to your account yet
          </p>
          <p className="mt-0.5 text-[11px] text-amber-800">
            Select an available community unit below to link your resident profile, or ask an admin to assign an occupied household unit.
          </p>
        </div>
      </div>

      {error && (
        <div className="mt-2.5 flex items-start gap-1.5 rounded-lg border border-rose-200 bg-rose-50 p-2 text-[11px] text-rose-700">
          <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {loading ? (
        <div className="mt-3 flex items-center gap-1.5 text-[11px] text-amber-800">
          <Loader2 className="h-3.5 w-3.5 animate-spin" />
          <span>Loading available apartments...</span>
        </div>
      ) : available.length === 0 ? (
        <p className="mt-2.5 text-[11px] text-amber-800">
          No unassigned apartments are currently open. Ask a community administrator to link your unit.
        </p>
      ) : (
        <form onSubmit={handleLink} className="mt-3 grid gap-2 sm:grid-cols-3">
          <select
            aria-label="Available apartment unit"
            value={selectedId}
            onChange={(e) => setSelectedId(e.target.value)}
            className="rounded-lg border border-amber-300 bg-white px-2.5 py-1.5 text-xs text-slate-900 focus:border-slate-900 focus:outline-none"
          >
            {available.map((apt) => (
              <option key={apt.id} value={apt.id}>
                Block {apt.block} · Unit {apt.unit_number}
                {apt.floor_number ? ` (Floor ${apt.floor_number})` : ''}
              </option>
            ))}
          </select>

          <select
            aria-label="Occupancy relationship"
            value={relationship}
            onChange={(e) =>
              setRelationship(e.target.value as 'owner' | 'tenant' | 'family')
            }
            className="rounded-lg border border-amber-300 bg-white px-2.5 py-1.5 text-xs text-slate-900 focus:border-slate-900 focus:outline-none"
          >
            <option value="owner">Owner</option>
            <option value="tenant">Tenant</option>
            <option value="family">Family Member</option>
          </select>

          <button
            type="submit"
            disabled={submitting || !selectedId}
            className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-slate-800 disabled:opacity-50"
          >
            {submitting ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <CheckCircle2 className="h-3.5 w-3.5" />
            )}
            {submitting ? 'Linking...' : 'Link Unit'}
          </button>
        </form>
      )}
    </div>
  )
}
