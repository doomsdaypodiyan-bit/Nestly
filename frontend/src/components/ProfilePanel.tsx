import { useState, type FormEvent } from 'react'
import { AlertCircle, CheckCircle2, User } from 'lucide-react'
import { ApiClientError, updateProfile } from '../lib/api'
import type { CurrentUser } from '../types/nestly'

interface ProfilePanelProps {
  accessToken: string
  user: CurrentUser
  onUpdated: (updated: CurrentUser) => void
}

export function ProfilePanel({ accessToken, user, onUpdated }: ProfilePanelProps) {
  const [displayName, setDisplayName] = useState(user.display_name)
  const [phone, setPhone] = useState(user.phone ?? '')
  const [saving, setSaving] = useState(false)
  const [feedback, setFeedback] = useState<{ type: 'ok' | 'err'; msg: string } | null>(null)

  async function handleSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    setFeedback(null)
    setSaving(true)
    try {
      const updated = await updateProfile(accessToken, {
        display_name: displayName.trim(),
        phone: phone.trim(),
      })
      onUpdated(updated)
      setFeedback({ type: 'ok', msg: 'Profile updated.' })
    } catch (err) {
      setFeedback({
        type: 'err',
        msg: err instanceof ApiClientError ? err.message : 'Failed to update profile.',
      })
    } finally {
      setSaving(false)
    }
  }

  return (
    <section className="max-w-xl rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
      <div className="flex items-center gap-2.5">
        <User className="h-5 w-5 text-slate-700" />
        <div>
          <h2 className="text-base font-semibold text-slate-900">Your profile</h2>
          <p className="text-xs text-slate-500">
            Role (<strong className="capitalize">{user.role}</strong>) is managed server-side and cannot be edited by clients.
          </p>
        </div>
      </div>

      {feedback && (
        <div
          className={`mt-4 flex items-start gap-2 rounded-lg border p-3 text-sm ${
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

      <form onSubmit={handleSubmit} className="mt-5 space-y-4">
        <div>
          <label className="block text-xs font-medium text-slate-700">Display name</label>
          <input
            type="text"
            required
            minLength={2}
            value={displayName}
            onChange={(e) => setDisplayName(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-700">Phone</label>
          <input
            type="text"
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            placeholder="+1-555-0101"
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        <button
          type="submit"
          disabled={saving}
          className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
        >
          {saving ? 'Saving...' : 'Save profile'}
        </button>
      </form>
    </section>
  )
}
