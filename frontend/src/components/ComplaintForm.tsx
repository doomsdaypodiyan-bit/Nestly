import { useState, type FormEvent } from 'react'
import { AlertCircle, CheckCircle2, Send } from 'lucide-react'
import { ApiClientError, submitComplaint } from '../lib/api'
import type {
  ApartmentSummary,
  Complaint,
  ComplaintCategory,
  ComplaintPriority,
} from '../types/nestly'

interface ComplaintFormProps {
  accessToken: string
  apartments: ApartmentSummary[]
  onCreated: (complaint: Complaint) => void
}

const CATEGORIES: { value: ComplaintCategory; label: string }[] = [
  { value: 'plumbing', label: 'Plumbing' },
  { value: 'electrical', label: 'Electrical' },
  { value: 'hvac', label: 'HVAC / Air Conditioning' },
  { value: 'cleaning', label: 'Cleaning & Sanitation' },
  { value: 'security', label: 'Security & Intercom' },
  { value: 'elevator', label: 'Elevator' },
  { value: 'common_area', label: 'Common Area' },
  { value: 'other', label: 'Other' },
]

const PRIORITIES: { value: ComplaintPriority; label: string }[] = [
  { value: 'low', label: 'Low' },
  { value: 'medium', label: 'Medium' },
  { value: 'high', label: 'High' },
  { value: 'urgent', label: 'Urgent' },
]

export function ComplaintForm({ accessToken, apartments, onCreated }: ComplaintFormProps) {
  const [category, setCategory] = useState<ComplaintCategory>('plumbing')
  const [priority, setPriority] = useState<ComplaintPriority>('medium')
  const [apartmentId, setApartmentId] = useState<string>(apartments[0]?.id ?? '')
  const [description, setDescription] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [success, setSuccess] = useState<string | null>(null)

  const selectedApartmentId = apartmentId || apartments[0]?.id || ''

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)
    setSuccess(null)

    const trimmed = description.trim()
    if (!selectedApartmentId) {
      setError('No active apartment is linked to your profile yet.')
      return
    }
    if (trimmed.length < 10) {
      setError('Please describe the issue in at least 10 characters.')
      return
    }

    setSubmitting(true)
    try {
      const created = await submitComplaint(accessToken, {
        category,
        priority,
        apartment_id: selectedApartmentId,
        description: trimmed,
      })
      setDescription('')
      setSuccess(`Complaint saved (${created.status}) for ${created.apartment_label ?? 'your unit'}.`)
      onCreated(created)
    } catch (err) {
      if (err instanceof ApiClientError) {
        setError(err.message)
      } else {
        setError('Unable to reach the backend API. Ensure FastAPI is running.')
      }
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
      <h2 className="text-base font-semibold text-slate-900">Submit a maintenance complaint</h2>
      <p className="mt-1 text-xs text-slate-500">
        Your resident identity and apartment access are verified by FastAPI before persistence.
      </p>

      {apartments.length === 0 && (
        <div className="mt-4 flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>
            No active apartment is linked to your account. Ask a community admin or run{' '}
            <code className="rounded bg-amber-100 px-1">seed_demo.py</code> to link a unit.
          </span>
        </div>
      )}

      {error && (
        <div className="mt-4 flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {success && (
        <div className="mt-4 flex items-start gap-2 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-700">
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{success}</span>
        </div>
      )}

      <form onSubmit={handleSubmit} className="mt-5 space-y-4">
        <div className="grid gap-4 sm:grid-cols-3">
          <div>
            <label htmlFor="apartment" className="block text-xs font-medium text-slate-700">
              Apartment
            </label>
            <select
              id="apartment"
              value={selectedApartmentId}
              onChange={(e) => setApartmentId(e.target.value)}
              disabled={apartments.length === 0}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-slate-900 focus:outline-none disabled:bg-slate-100"
            >
              {apartments.length === 0 ? (
                <option value="">No linked unit</option>
              ) : (
                apartments.map((apt) => (
                  <option key={apt.id} value={apt.id}>
                    Block {apt.block} · {apt.unit_number} ({apt.relationship})
                  </option>
                ))
              )}
            </select>
          </div>

          <div>
            <label htmlFor="category" className="block text-xs font-medium text-slate-700">
              Category
            </label>
            <select
              id="category"
              value={category}
              onChange={(e) => setCategory(e.target.value as ComplaintCategory)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
            >
              {CATEGORIES.map((item) => (
                <option key={item.value} value={item.value}>
                  {item.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="priority" className="block text-xs font-medium text-slate-700">
              Requested priority
            </label>
            <select
              id="priority"
              value={priority}
              onChange={(e) => setPriority(e.target.value as ComplaintPriority)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
            >
              {PRIORITIES.map((item) => (
                <option key={item.value} value={item.value}>
                  {item.label}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div>
          <label htmlFor="description" className="block text-xs font-medium text-slate-700">
            Description (min 10 characters)
          </label>
          <textarea
            id="description"
            required
            rows={3}
            minLength={10}
            maxLength={2000}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Describe the issue, exact location, and any access notes..."
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
          />
        </div>

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={submitting || apartments.length === 0}
            className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <Send className="h-4 w-4" />
            {submitting ? 'Submitting...' : 'Submit complaint'}
          </button>
        </div>
      </form>
    </section>
  )
}
