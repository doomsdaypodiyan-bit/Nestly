import { useState, type FormEvent } from 'react'
import {
  AlertCircle,
  Ban,
  CheckCircle2,
  Clock,
  Loader2,
  LogOut,
  MailCheck,
  RefreshCw,
  ShieldAlert,
  UserCheck,
} from 'lucide-react'
import { ApiClientError, updateProfile } from '../lib/api'
import { supabase } from '../lib/supabase'
import type { CurrentUser } from '../types/nestly'

interface AccountOnboardingPanelProps {
  accessToken: string
  user: CurrentUser
  onProfileUpdated: (updated: CurrentUser) => void
  onRefreshStatus: () => void
  onSignOut: () => void
  signingOut: boolean
}

export function AccountOnboardingPanel({
  accessToken,
  user,
  onProfileUpdated,
  onRefreshStatus,
  onSignOut,
  signingOut,
}: AccountOnboardingPanelProps) {
  const [displayName, setDisplayName] = useState(user.display_name)
  const [phone, setPhone] = useState(user.phone ?? '')
  const [skillsInput, setSkillsInput] = useState(user.skills.join(', '))
  const [saving, setSaving] = useState(false)
  const [resending, setResending] = useState(false)
  const [feedback, setFeedback] = useState<{ kind: 'ok' | 'err'; text: string } | null>(null)

  const isPending = user.status === 'pending'

  async function handleCompleteProfile(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    setFeedback(null)
    if (displayName.trim().length < 2) {
      setFeedback({ kind: 'err', text: 'Full name must be at least 2 characters.' })
      return
    }
    if (phone.trim().length < 5) {
      setFeedback({ kind: 'err', text: 'Enter a valid contact phone number.' })
      return
    }

    setSaving(true)
    try {
      const skills =
        user.role === 'maintenance'
          ? skillsInput
              .split(',')
              .map((s) => s.trim().toLowerCase())
              .filter(Boolean)
          : undefined

      const updated = await updateProfile(accessToken, {
        display_name: displayName.trim(),
        phone: phone.trim(),
        skills,
      })
      onProfileUpdated(updated)
      setFeedback({
        kind: 'ok',
        text: updated.email_verified
          ? 'Profile completed! Your account is now ready for Administrator approval.'
          : 'Profile saved. Please verify your email address so an Administrator can activate your account.',
      })
    } catch (err) {
      setFeedback({
        kind: 'err',
        text: err instanceof ApiClientError ? err.message : 'Unable to save profile.',
      })
    } finally {
      setSaving(false)
    }
  }

  async function handleResendVerification() {
    if (!supabase || !user.email) return
    setFeedback(null)
    setResending(true)
    try {
      const { error } = await supabase.auth.resend({
        type: 'signup',
        email: user.email,
        options: {
          emailRedirectTo: window.location.origin,
        },
      })
      if (error) {
        setFeedback({ kind: 'err', text: error.message })
      } else {
        setFeedback({
          kind: 'ok',
          text: `Verification email sent to ${user.email}. Click the link in your inbox, then refresh.`,
        })
      }
    } catch (err) {
      setFeedback({
        kind: 'err',
        text: err instanceof Error ? err.message : 'Could not resend verification email.',
      })
    } finally {
      setResending(false)
    }
  }

  if (!isPending) {
    return (
      <main className="mx-auto max-w-xl px-4 py-12">
        <div className="rounded-2xl border border-rose-200 bg-white p-6 shadow-sm">
          <div className="flex items-start gap-3">
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-rose-50 text-rose-600">
              {user.status === 'suspended' ? (
                <ShieldAlert className="h-5 w-5" />
              ) : (
                <Ban className="h-5 w-5" />
              )}
            </span>
            <div className="min-w-0 flex-1">
              <span className="inline-flex items-center rounded-full border border-rose-200 bg-rose-50 px-2.5 py-0.5 text-[11px] font-semibold uppercase text-rose-700">
                Status: {user.status}
              </span>
              <h1 className="mt-2 text-lg font-bold text-slate-900">
                Account access is currently {user.status}
              </h1>
              <p className="mt-1 text-xs leading-relaxed text-slate-600">
                Your Nestly <strong className="capitalize">{user.role}</strong> account (
                {user.email ?? user.display_name}) does not currently have active permissions.
              </p>
              {user.status_reason && (
                <div className="mt-3 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-xs text-slate-700">
                  <strong className="text-slate-900">Administrator note:</strong>{' '}
                  {user.status_reason}
                </div>
              )}
              <div className="mt-5 flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={onRefreshStatus}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  <RefreshCw className="h-3.5 w-3.5" />
                  Check Status
                </button>
                <button
                  type="button"
                  onClick={onSignOut}
                  disabled={signingOut}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
                >
                  <LogOut className="h-3.5 w-3.5" />
                  {signingOut ? 'Signing out...' : 'Sign out'}
                </button>
              </div>
            </div>
          </div>
        </div>
      </main>
    )
  }

  return (
    <main className="mx-auto max-w-2xl px-4 py-8 sm:py-12">
      <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-5">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-200 bg-amber-50 px-3 py-0.5 text-[11px] font-semibold uppercase text-amber-800">
              <Clock className="h-3 w-3" />
              Pending Admin Activation · {user.role}
            </span>
            <h1 className="mt-2.5 text-xl font-bold text-slate-900">
              Complete Staff Onboarding
            </h1>
            <p className="mt-1 text-xs text-slate-500">
              Staff accounts require verified email, completed profile details, and Administrator
              approval before accessing operational dashboards.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onRefreshStatus}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Refresh
            </button>
            <button
              type="button"
              onClick={onSignOut}
              disabled={signingOut}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <LogOut className="h-3.5 w-3.5" />
              Sign out
            </button>
          </div>
        </div>

        {/* 3-Step Activation Progress */}
        <div className="mt-5 grid gap-3 sm:grid-cols-3">
          <div
            className={`rounded-2xl border p-3.5 text-xs ${
              user.email_verified
                ? 'border-emerald-200 bg-emerald-50/70 text-emerald-900'
                : 'border-amber-200 bg-amber-50/70 text-amber-900'
            }`}
          >
            <div className="flex items-center justify-between font-semibold">
              <span>1. Email Verified</span>
              {user.email_verified ? (
                <CheckCircle2 className="h-4 w-4 text-emerald-600" />
              ) : (
                <MailCheck className="h-4 w-4 text-amber-600" />
              )}
            </div>
            <p className="mt-1 text-[11px] opacity-85">
              {user.email_verified
                ? `${user.email ?? 'Email'} confirmed`
                : 'Confirm the verification link sent to your email'}
            </p>
            {!user.email_verified && user.email && (
              <button
                type="button"
                disabled={resending}
                onClick={() => void handleResendVerification()}
                className="mt-2 rounded-lg bg-amber-700 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-amber-800 disabled:opacity-50"
              >
                {resending ? 'Sending...' : 'Resend link'}
              </button>
            )}
          </div>

          <div
            className={`rounded-2xl border p-3.5 text-xs ${
              user.profile_completed
                ? 'border-emerald-200 bg-emerald-50/70 text-emerald-900'
                : 'border-indigo-200 bg-indigo-50/70 text-indigo-900'
            }`}
          >
            <div className="flex items-center justify-between font-semibold">
              <span>2. Profile Details</span>
              {user.profile_completed ? (
                <CheckCircle2 className="h-4 w-4 text-emerald-600" />
              ) : (
                <UserCheck className="h-4 w-4 text-indigo-600" />
              )}
            </div>
            <p className="mt-1 text-[11px] opacity-85">
              {user.profile_completed
                ? 'Full name and contact phone saved'
                : 'Fill out your name, phone, and role details below'}
            </p>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-slate-50 p-3.5 text-xs text-slate-800">
            <div className="flex items-center justify-between font-semibold">
              <span>3. Admin Approval</span>
              <Clock className="h-4 w-4 text-slate-500" />
            </div>
            <p className="mt-1 text-[11px] text-slate-600">
              {user.email_verified && user.profile_completed
                ? 'Ready — awaiting an Administrator to activate your account'
                : 'Available once Steps 1 and 2 are complete'}
            </p>
          </div>
        </div>

        {feedback && (
          <div
            className={`mt-5 flex items-start gap-2 rounded-xl border p-3 text-xs ${
              feedback.kind === 'ok'
                ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
                : 'border-rose-200 bg-rose-50 text-rose-700'
            }`}
          >
            {feedback.kind === 'ok' ? (
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
            ) : (
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            )}
            <span>{feedback.text}</span>
          </div>
        )}

        <form onSubmit={handleCompleteProfile} className="mt-5 space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-semibold text-slate-700">Full Name</label>
              <input
                type="text"
                required
                minLength={2}
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
                placeholder="Alex Guard"
                className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700">
                Contact Phone Number
              </label>
              <input
                type="text"
                required
                minLength={5}
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder="+1-555-0140"
                className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
              />
            </div>
          </div>

          {user.role === 'maintenance' && (
            <div>
              <label className="block text-xs font-semibold text-slate-700">
                Maintenance Skills (comma-separated)
              </label>
              <input
                type="text"
                value={skillsInput}
                onChange={(e) => setSkillsInput(e.target.value)}
                placeholder="plumbing, electrical, hvac, elevator"
                className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
              />
            </div>
          )}

          <div className="flex items-center justify-between pt-1">
            <span className="text-[11px] text-slate-500">
              Assigned role: <strong className="capitalize">{user.role}</strong>
            </span>
            <button
              type="submit"
              disabled={saving}
              className="inline-flex items-center gap-2 rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
            >
              {saving && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
              {saving
                ? 'Saving profile...'
                : user.profile_completed
                  ? 'Update Profile'
                  : 'Complete Staff Profile'}
            </button>
          </div>
        </form>
      </div>
    </main>
  )
}
