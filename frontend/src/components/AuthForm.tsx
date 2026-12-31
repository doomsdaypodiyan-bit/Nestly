import { useEffect, useState, type FormEvent } from 'react'
import {
  AlertCircle,
  CheckCircle2,
  Eye,
  EyeOff,
  Home,
  Loader2,
  Lock,
  Mail,
  Shield,
  ShieldCheck,
  Sparkles,
  UserPlus,
  Wrench,
} from 'lucide-react'
import { ENTITY_ORDER, ENTITY_PORTALS } from '../lib/entityPortals'
import { isSupabaseConfigured, supabase } from '../lib/supabase'
import type { UserRole } from '../types/nestly'
import { GoogleAuthButton } from './GoogleAuthButton'

const ENTITY_ICONS: Record<UserRole, typeof Home> = {
  resident: Home,
  security: ShieldCheck,
  admin: Shield,
  maintenance: Wrench,
}

const ROLE_SUMMARIES: Record<UserRole, string> = {
  resident: 'Public registration enabled · Dashboard, maintenance, visitors & groceries',
  security: 'Admin-invited · Gate verification, deliveries & security alerts',
  maintenance: 'Admin-invited · Assigned repair tickets & field resolution updates',
  admin: 'Role-protected · Approvals, staff onboarding, dispatch & AI Control Center',
}

export interface AuthExternalError {
  message: string
  actualRole?: UserRole
}

interface AuthFormProps {
  initialMode?: 'signin' | 'signup'
  externalError?: AuthExternalError | null
  onClearExternalError?: () => void
}

export function AuthForm({
  initialMode = 'signin',
  externalError = null,
  onClearExternalError,
}: AuthFormProps) {
  const [mode, setMode] = useState<'signin' | 'signup'>(initialMode)
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [displayName, setDisplayName] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [info, setInfo] = useState<string | null>(null)

  useEffect(() => {
    setMode(initialMode)
    setError(null)
    setInfo(null)
    setShowPassword(false)
  }, [initialMode])

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)
    setInfo(null)
    onClearExternalError?.()

    if (!supabase) {
      setError('Supabase environment variables are not configured in frontend/.env.')
      return
    }
    if (!email.trim() || !password) {
      setError('Email and password are required.')
      return
    }
    if (mode === 'signup' && password.length < 6) {
      setError('Password must be at least 6 characters.')
      return
    }

    setLoading(true)
    try {
      if (mode === 'signin') {
        const { error: signInError } = await supabase.auth.signInWithPassword({
          email: email.trim(),
          password,
        })
        if (signInError) {
          setError(signInError.message)
        }
      } else {
        const { data, error: signUpError } = await supabase.auth.signUp({
          email: email.trim(),
          password,
          options: {
            emailRedirectTo: window.location.origin,
            data: {
              display_name: displayName.trim() || email.trim().split('@')[0],
            },
          },
        })
        if (signUpError) {
          setError(signUpError.message)
        } else if (!data.session) {
          setInfo(
            'Account created! Please confirm your email address using the link we sent, then sign in.',
          )
          setMode('signin')
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed.')
    } finally {
      setLoading(false)
    }
  }

  const displayedError = error ?? externalError?.message ?? null

  return (
    <section
      aria-label="Nestly unified login"
      className="mx-auto max-w-6xl py-2 sm:py-4"
    >
      <div className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-slate-950 via-slate-900 to-emerald-950 p-5 shadow-2xl sm:p-8 lg:p-10">
        <div className="pointer-events-none absolute inset-0 bg-slide-grid opacity-80" />
        <div className="pointer-events-none absolute -top-24 -left-20 h-72 w-72 rounded-full bg-emerald-500/20 blur-3xl" />
        <div className="pointer-events-none absolute -right-16 -bottom-24 h-72 w-72 rounded-full bg-indigo-500/20 blur-3xl" />

        <div className="relative grid items-stretch gap-8 lg:grid-cols-12">
          {/* Left Unified Portal Overview */}
          <div className="flex flex-col justify-between text-white lg:col-span-7">
            <div>
              <div className="flex flex-wrap items-center gap-2.5">
                <span className="inline-flex items-center gap-2 rounded-full border border-emerald-400/35 bg-white/10 px-3.5 py-1 text-xs font-semibold text-white backdrop-blur-md">
                  <Sparkles className="h-3.5 w-3.5 text-emerald-300" />
                  <span>UNIFIED COMMUNITY AUTHENTICATION</span>
                  <span className="text-white/40">·</span>
                  <span className="text-emerald-200">Auto-Routed by Role</span>
                </span>
              </div>

              <h1 className="mt-5 text-3xl font-extrabold tracking-tight text-white sm:text-4xl">
                One sign-in for your entire community
              </h1>
              <p className="mt-3 max-w-xl text-sm leading-relaxed text-slate-200 sm:text-base">
                Sign in once with Email or Google. Nestly verifies your role and account status
                through Supabase Auth and FastAPI, then opens the exact workspace for your role.
              </p>

              {/* 2x2 Role Capability Showcase */}
              <div className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-2">
                {ENTITY_ORDER.map((role) => {
                  const portal = ENTITY_PORTALS[role]
                  const Icon = ENTITY_ICONS[role]
                  return (
                    <div
                      key={role}
                      className="rounded-2xl border border-white/12 bg-white/[0.07] p-4 backdrop-blur-md"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-white">
                          <Icon className={`h-3.5 w-3.5 ${portal.accentLightTextClass}`} />
                          {portal.shortLabel}
                        </span>
                        <span className="rounded-full border border-white/15 bg-black/25 px-2 py-0.5 text-[10px] font-medium text-slate-200">
                          {role === 'resident' ? 'Public Sign-Up' : 'Staff / Admin'}
                        </span>
                      </div>
                      <p className="mt-2 text-xs leading-relaxed text-slate-300">
                        {ROLE_SUMMARIES[role]}
                      </p>
                    </div>
                  )
                })}
              </div>
            </div>

            <div className="mt-7 border-t border-white/12 pt-5">
              <p className="max-w-xl text-xs leading-relaxed text-slate-300">
                <strong className="font-semibold text-white">Staff onboarding workflow:</strong>{' '}
                Security and Maintenance staff are invited by a Community Admin, verify their email,
                complete their profile, and receive Admin approval before workspace activation.
              </p>
            </div>
          </div>

          {/* Right Common Auth Card */}
          <div className="flex items-center lg:col-span-5">
            <div className="w-full rounded-2xl bg-white p-6 shadow-2xl ring-1 ring-slate-900/10 sm:p-7">
              <div className="mb-5">
                <div className="flex items-center justify-between gap-2">
                  <span
                    className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${
                      mode === 'signup'
                        ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
                        : 'border-slate-200 bg-slate-100 text-slate-700'
                    }`}
                  >
                    {mode === 'signup' ? (
                      <>
                        <UserPlus className="h-3 w-3" />
                        Resident Registration
                      </>
                    ) : (
                      <>
                        <ShieldCheck className="h-3 w-3" />
                        Resident · Staff · Admin
                      </>
                    )}
                  </span>
                </div>

                <h2 className="mt-3 text-xl font-bold tracking-tight text-slate-900">
                  {mode === 'signin' ? 'Sign in to Nestly' : 'Create Resident Account'}
                </h2>
                <p className="mt-1 text-xs leading-relaxed text-slate-500">
                  {mode === 'signin'
                    ? 'You will be redirected to your Resident, Security, Maintenance, or Admin dashboard.'
                    : 'Public registration creates a Resident account. Staff members must use an Admin invite.'}
                </p>
              </div>

              {!isSupabaseConfigured && (
                <div className="mb-4 flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                  <div>
                    <p className="font-semibold">Supabase configuration missing</p>
                    <p className="mt-0.5">
                      Copy <code className="rounded bg-amber-100 px-1">frontend/.env.example</code>{' '}
                      to <code className="rounded bg-amber-100 px-1">frontend/.env</code> and set{' '}
                      <code className="rounded bg-amber-100 px-1">VITE_SUPABASE_URL</code> and{' '}
                      <code className="rounded bg-amber-100 px-1">VITE_SUPABASE_ANON_KEY</code>.
                    </p>
                  </div>
                </div>
              )}

              {displayedError && (
                <div
                  role="alert"
                  className="mb-4 flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800"
                >
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
                  <span className="leading-relaxed">{displayedError}</span>
                </div>
              )}

              {info && (
                <div
                  role="status"
                  className="mb-4 flex items-start gap-2 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-800"
                >
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                  <span>{info}</span>
                </div>
              )}

              <form onSubmit={handleSubmit} className="space-y-4">
                {mode === 'signup' && (
                  <div>
                    <label
                      htmlFor="displayName"
                      className="block text-xs font-semibold text-slate-700"
                    >
                      Full name
                    </label>
                    <input
                      id="displayName"
                      type="text"
                      autoComplete="name"
                      value={displayName}
                      onChange={(e) => setDisplayName(e.target.value)}
                      placeholder="Aarav Mehta"
                      className="mt-1.5 w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 transition focus:border-emerald-600 focus:ring-2 focus:ring-emerald-600/20 focus:outline-none"
                    />
                  </div>
                )}

                <div>
                  <label htmlFor="email" className="block text-xs font-semibold text-slate-700">
                    Email address
                  </label>
                  <div className="relative mt-1.5">
                    <Mail className="pointer-events-none absolute top-3 left-3.5 h-4 w-4 text-slate-400" />
                    <input
                      id="email"
                      type="email"
                      required
                      autoComplete="email"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="you@nestly.app"
                      className="w-full rounded-xl border border-slate-300 bg-white py-2.5 pr-3.5 pl-10 text-sm text-slate-900 transition focus:border-slate-900 focus:ring-2 focus:ring-slate-900/15 focus:outline-none"
                    />
                  </div>
                </div>

                <div>
                  <label htmlFor="password" className="block text-xs font-semibold text-slate-700">
                    Password
                  </label>
                  <div className="relative mt-1.5">
                    <Lock className="pointer-events-none absolute top-3 left-3.5 h-4 w-4 text-slate-400" />
                    <input
                      id="password"
                      type={showPassword ? 'text' : 'password'}
                      required
                      autoComplete={mode === 'signup' ? 'new-password' : 'current-password'}
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="Enter your password"
                      className="w-full rounded-xl border border-slate-300 bg-white py-2.5 pr-10 pl-10 text-sm text-slate-900 transition focus:border-slate-900 focus:ring-2 focus:ring-slate-900/15 focus:outline-none"
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword((prev) => !prev)}
                      aria-label={showPassword ? 'Hide password' : 'Show password'}
                      className="absolute top-2 right-2 rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-100 hover:text-slate-700 focus-visible:outline-2 focus-visible:outline-slate-900"
                    >
                      {showPassword ? (
                        <EyeOff className="h-4 w-4" />
                      ) : (
                        <Eye className="h-4 w-4" />
                      )}
                    </button>
                  </div>
                </div>

                <button
                  type="submit"
                  disabled={loading || !isSupabaseConfigured}
                  className="flex w-full items-center justify-center gap-2 rounded-xl bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-slate-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-slate-900 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {loading && <Loader2 className="h-4 w-4 animate-spin" />}
                  {loading
                    ? mode === 'signin'
                      ? 'Signing in...'
                      : 'Creating resident account...'
                    : mode === 'signin'
                      ? 'Sign in'
                      : 'Create resident account'}
                </button>
              </form>

              <div className="my-4 flex items-center gap-3">
                <div className="h-px flex-1 bg-slate-200" />
                <span className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
                  or
                </span>
                <div className="h-px flex-1 bg-slate-200" />
              </div>

              <GoogleAuthButton
                variant="light"
                pendingRole={null}
                disabled={loading}
                onBeforeStart={() => {
                  setError(null)
                  setInfo(null)
                  onClearExternalError?.()
                }}
                onError={(message) => setError(message)}
              />

              <div className="mt-5 border-t border-slate-100 pt-4 text-center text-xs text-slate-500">
                {mode === 'signin' ? (
                  <>
                    New resident to Nestly?{' '}
                    <button
                      type="button"
                      onClick={() => {
                        setMode('signup')
                        setError(null)
                        setInfo(null)
                      }}
                      className="font-semibold text-slate-900 underline underline-offset-2 hover:text-emerald-700"
                    >
                      Register as Resident
                    </button>
                  </>
                ) : (
                  <>
                    Already have an account?{' '}
                    <button
                      type="button"
                      onClick={() => {
                        setMode('signin')
                        setError(null)
                        setInfo(null)
                      }}
                      className="font-semibold text-slate-900 underline underline-offset-2 hover:text-emerald-700"
                    >
                      Sign in
                    </button>
                  </>
                )}
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  )
}
