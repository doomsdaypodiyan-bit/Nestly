import { useEffect, useState, type FormEvent } from 'react'
import {
  AlertCircle,
  ArrowLeft,
  Check,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Eye,
  EyeOff,
  Home,
  Loader2,
  Lock,
  Mail,
  Shield,
  ShieldCheck,
  Sparkles,
  Wrench,
} from 'lucide-react'
import { ENTITY_ORDER, ENTITY_PORTALS } from '../lib/entityPortals'
import {
  consumePendingOAuthEntity,
  getOAuthRedirectUrl,
  isSupabaseConfigured,
  savePendingOAuthEntity,
  supabase,
} from '../lib/supabase'
import type { UserRole } from '../types/nestly'

const ENTITY_ICONS: Record<UserRole, typeof Home> = {
  resident: Home,
  security: ShieldCheck,
  admin: Shield,
  technician: Wrench,
}

export interface AuthExternalError {
  message: string
  actualRole?: UserRole
}

interface AuthFormProps {
  entity: UserRole
  initialMode?: 'signin' | 'signup'
  slideDirection?: 'forward' | 'backward'
  externalError?: AuthExternalError | null
  onBackToHub: () => void
  onSelectEntity: (role: UserRole, mode?: 'signin' | 'signup') => void
  onClearExternalError?: () => void
}

export function AuthForm({
  entity,
  initialMode = 'signin',
  slideDirection = 'forward',
  externalError = null,
  onBackToHub,
  onSelectEntity,
  onClearExternalError,
}: AuthFormProps) {
  const portal = ENTITY_PORTALS[entity]
  const PortalIcon = ENTITY_ICONS[entity]

  const currentIndex = ENTITY_ORDER.indexOf(entity)
  const prevRole = ENTITY_ORDER[(currentIndex - 1 + ENTITY_ORDER.length) % ENTITY_ORDER.length]
  const nextRole = ENTITY_ORDER[(currentIndex + 1) % ENTITY_ORDER.length]

  const [mode, setMode] = useState<'signin' | 'signup'>(
    portal.allowSignup ? initialMode : 'signin',
  )
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [displayName, setDisplayName] = useState('')
  const [loading, setLoading] = useState(false)
  const [googleLoading, setGoogleLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [info, setInfo] = useState<string | null>(null)

  useEffect(() => {
    setMode(portal.allowSignup ? initialMode : 'signin')
    setError(null)
    setInfo(null)
    setShowPassword(false)
    setGoogleLoading(false)
  }, [entity, initialMode, portal.allowSignup])

  // Keyboard Left/Right slide navigation when not typing in form fields
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null
      if (
        target &&
        (target.tagName === 'INPUT' ||
          target.tagName === 'TEXTAREA' ||
          target.tagName === 'SELECT' ||
          target.isContentEditable)
      ) {
        return
      }
      if (event.key === 'ArrowLeft') {
        event.preventDefault()
        onClearExternalError?.()
        onSelectEntity(prevRole, 'signin')
      } else if (event.key === 'ArrowRight') {
        event.preventDefault()
        onClearExternalError?.()
        onSelectEntity(nextRole, 'signin')
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [nextRole, onClearExternalError, onSelectEntity, prevRole])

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
            'Account created! Please confirm your email if verification is enabled, then sign in.',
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

  async function handleGoogleSignIn() {
    setError(null)
    setInfo(null)
    onClearExternalError?.()

    if (!supabase) {
      setError('Supabase environment variables are not configured in frontend/.env.')
      return
    }

    setGoogleLoading(true)
    savePendingOAuthEntity(entity)
    try {
      const { error: oauthError } = await supabase.auth.signInWithOAuth({
        provider: 'google',
        options: {
          redirectTo: getOAuthRedirectUrl(),
          queryParams: {
            prompt: 'select_account',
          },
        },
      })
      if (oauthError) {
        consumePendingOAuthEntity()
        setError(oauthError.message)
        setGoogleLoading(false)
      }
    } catch (err) {
      consumePendingOAuthEntity()
      setError(err instanceof Error ? err.message : 'Unable to start Google sign-in.')
      setGoogleLoading(false)
    }
  }

  const displayedError = error ?? externalError?.message ?? null
  const slideAnimClass =
    slideDirection === 'backward' ? 'animate-slide-backward' : 'animate-slide-forward'

  return (
    <section
      aria-label={`${portal.portalTitle} login slide`}
      className="mx-auto max-w-6xl py-2 sm:py-4"
    >
      {/* Top Selected Role Indicator + Slide Deck Controls */}
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={onBackToHub}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 shadow-2xs transition hover:bg-slate-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-slate-900"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Change Role
          </button>

          <div
            role="status"
            aria-live="polite"
            className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs font-semibold shadow-2xs ${portal.badgeClass}`}
          >
            <Check className="h-3.5 w-3.5" />
            <span>Selected Role: {portal.shortLabel}</span>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <nav
            aria-label="Entity login slides"
            className="flex flex-wrap items-center gap-1 rounded-xl border border-slate-200 bg-white p-1 shadow-2xs"
          >
            {ENTITY_ORDER.map((role) => {
              const item = ENTITY_PORTALS[role]
              const active = role === entity
              return (
                <a
                  key={role}
                  href={item.path}
                  aria-current={active ? 'page' : undefined}
                  onClick={(e) => {
                    e.preventDefault()
                    onClearExternalError?.()
                    onSelectEntity(role, 'signin')
                  }}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-semibold transition focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-slate-900 ${active
                    ? item.pillActiveClass
                    : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                    }`}
                >
                  <span className="font-mono text-[10px] opacity-75">{item.slideNumber}</span>
                  <span>{item.shortLabel}</span>
                </a>
              )
            })}
          </nav>

          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={() => {
                onClearExternalError?.()
                onSelectEntity(prevRole, 'signin')
              }}
              aria-label={`Previous slide: ${ENTITY_PORTALS[prevRole].portalTitle}`}
              title={`Previous: ${ENTITY_PORTALS[prevRole].shortLabel}`}
              className="flex h-8 w-8 items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-700 shadow-2xs transition hover:bg-slate-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-slate-900"
            >
              <ChevronLeft className="h-4 w-4" />
            </button>
            <button
              type="button"
              onClick={() => {
                onClearExternalError?.()
                onSelectEntity(nextRole, 'signin')
              }}
              aria-label={`Next slide: ${ENTITY_PORTALS[nextRole].portalTitle}`}
              title={`Next: ${ENTITY_PORTALS[nextRole].shortLabel}`}
              className="flex h-8 w-8 items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-700 shadow-2xs transition hover:bg-slate-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-slate-900"
            >
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>
        </div>
      </div>

      {/* Individual Full-Stage Entity Slide */}
      <div
        key={entity}
        className={`relative overflow-hidden rounded-3xl bg-gradient-to-br p-5 shadow-2xl sm:p-8 lg:p-10 ${portal.stageGradientClass} ${slideAnimClass}`}
      >
        {/* Atmospheric Grid + Radial Spotlights */}
        <div className="pointer-events-none absolute inset-0 bg-slide-grid opacity-80" />
        <div
          className={`pointer-events-none absolute -top-24 -left-20 h-72 w-72 rounded-full blur-3xl ${portal.glowPrimaryClass}`}
        />
        <div
          className={`pointer-events-none absolute -right-16 -bottom-24 h-72 w-72 rounded-full blur-3xl ${portal.glowSecondaryClass}`}
        />

        <div className="relative grid items-stretch gap-8 lg:grid-cols-12">
          {/* Left Slide Showcase Column */}
          <div className="flex flex-col justify-between text-white lg:col-span-7">
            <div>
              <div className="flex flex-wrap items-center gap-2.5">
                <span
                  className={`inline-flex items-center gap-2 rounded-full border bg-white/10 px-3.5 py-1 text-xs font-semibold backdrop-blur-md ${portal.accentBorderClass} text-white`}
                >
                  <PortalIcon className={`h-3.5 w-3.5 ${portal.accentLightTextClass}`} />
                  <span>
                    SLIDE {portal.slideNumber} / 04
                  </span>
                  <span className="text-white/40">·</span>
                  <span className={portal.accentLightTextClass}>{portal.heroEyebrow}</span>
                </span>
                <code className="rounded-full border border-white/15 bg-black/25 px-3 py-1 text-[11px] font-medium text-slate-200">
                  {portal.path}
                </code>
              </div>

              <h2 className="mt-5 text-3xl font-extrabold tracking-tight text-white sm:text-4xl">
                {portal.heroHeadline}
              </h2>
              <p className="mt-3 max-w-xl text-sm leading-relaxed text-slate-200 sm:text-base">
                {portal.tagline}
              </p>

              {/* 2x2 Bento Feature Showcase Grid */}
              <div className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-2">
                {portal.bentoCards.map((tile) => (
                  <div
                    key={tile.label}
                    className="rounded-2xl border border-white/12 bg-white/[0.07] p-4 backdrop-blur-md transition hover:bg-white/[0.1]"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-300">
                        {tile.label}
                      </span>
                      <Sparkles className={`h-3.5 w-3.5 ${portal.accentLightTextClass}`} />
                    </div>
                    <p className="mt-1 text-base font-bold text-white">{tile.metric}</p>
                    <p className="mt-1 text-xs leading-relaxed text-slate-300">{tile.detail}</p>
                  </div>
                ))}
              </div>
            </div>

            {/* Slide Footer: Provisioning Note + Pagination Dots */}
            <div className="mt-7 flex flex-col gap-4 border-t border-white/12 pt-5 sm:flex-row sm:items-end sm:justify-between">
              <p className="max-w-md text-xs leading-relaxed text-slate-300">
                {portal.provisionNote}
              </p>

              <div className="flex items-center gap-2 self-start sm:self-auto" aria-label="Slide pagination">
                {ENTITY_ORDER.map((role) => {
                  const active = role === entity
                  return (
                    <button
                      key={role}
                      type="button"
                      aria-label={`Jump to slide ${ENTITY_PORTALS[role].slideNumber}: ${ENTITY_PORTALS[role].shortLabel}`}
                      aria-pressed={active}
                      onClick={() => {
                        onClearExternalError?.()
                        onSelectEntity(role, 'signin')
                      }}
                      className={`h-2.5 rounded-full transition-all focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white ${active ? 'w-8 bg-white' : 'w-2.5 bg-white/35 hover:bg-white/60'
                        }`}
                    />
                  )
                })}
              </div>
            </div>
          </div>

          {/* Right Floating Auth Card Column */}
          <div className="flex items-center lg:col-span-5">
            <div className="w-full rounded-2xl bg-white p-6 shadow-2xl ring-1 ring-slate-900/10 sm:p-7">
              <div className="mb-5">
                <div className="flex items-center justify-between gap-2">
                  <span
                    className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${portal.badgeClass}`}
                  >
                    <PortalIcon className="h-3 w-3" />
                    Selected: {portal.shortLabel}
                  </span>
                  <span className="font-mono text-[11px] font-medium text-slate-400">
                    {portal.slideNumber} / 04
                  </span>
                </div>

                <h1 className="mt-3 text-xl font-bold tracking-tight text-slate-900">
                  {mode === 'signin' ? portal.loginHeading : 'Create Resident Account'}
                </h1>
                <p className="mt-1 text-xs leading-relaxed text-slate-500">
                  Role isolation is enforced server-side via Supabase Auth and FastAPI.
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
                  className="mb-4 rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800"
                >
                  <div className="flex items-start gap-2">
                    <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
                    <span className="leading-relaxed">{displayedError}</span>
                  </div>
                  {externalError?.actualRole && externalError.actualRole !== entity && (
                    <div className="mt-2.5 pl-6">
                      <button
                        type="button"
                        onClick={() => {
                          const target = externalError.actualRole!
                          onClearExternalError?.()
                          onSelectEntity(target, 'signin')
                        }}
                        className="rounded-lg bg-rose-700 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-rose-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-rose-700"
                      >
                        Switch to {ENTITY_PORTALS[externalError.actualRole].portalTitle} Slide
                      </button>
                    </div>
                  )}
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
                {mode === 'signup' && portal.allowSignup && (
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
                      className={`mt-1.5 w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 transition focus:outline-none ${portal.ringClass}`}
                    />
                  </div>
                )}

                <div>
                  <label htmlFor="email" className="block text-xs font-semibold text-slate-700">
                    {portal.shortLabel} email address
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
                      placeholder={portal.emailPlaceholder}
                      className={`w-full rounded-xl border border-slate-300 bg-white py-2.5 pr-3.5 pl-10 text-sm text-slate-900 transition focus:outline-none ${portal.ringClass}`}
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
                      className={`w-full rounded-xl border border-slate-300 bg-white py-2.5 pr-10 pl-10 text-sm text-slate-900 transition focus:outline-none ${portal.ringClass}`}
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
                  disabled={loading || googleLoading || !isSupabaseConfigured}
                  className={`flex w-full items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold transition focus-visible:outline-2 focus-visible:outline-offset-2 disabled:cursor-not-allowed disabled:opacity-50 ${portal.buttonClass}`}
                >
                  {loading && <Loader2 className="h-4 w-4 animate-spin" />}
                  {loading
                    ? mode === 'signin'
                      ? `Verifying ${portal.shortLabel} Session...`
                      : 'Creating resident account...'
                    : mode === 'signin'
                      ? `Sign in to ${portal.portalTitle}`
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

              <button
                type="button"
                onClick={() => void handleGoogleSignIn()}
                disabled={loading || googleLoading || !isSupabaseConfigured}
                className="flex w-full items-center justify-center gap-2.5 rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 shadow-2xs transition hover:bg-slate-50 hover:text-slate-900 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-slate-900 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {googleLoading ? (
                  <Loader2 className="h-4 w-4 animate-spin text-slate-600" />
                ) : (
                  <svg
                    aria-hidden="true"
                    className="h-4 w-4 shrink-0"
                    viewBox="0 0 24 24"
                  >
                    <path
                      fill="#4285F4"
                      d="M23.745 12.27c0-.7-.06-1.4-.19-2.07H12v4.51h6.6c-.29 1.52-1.14 2.82-2.4 3.68v3.05h3.88c2.27-2.09 3.665-5.17 3.665-9.17Z"
                    />
                    <path
                      fill="#34A853"
                      d="M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.88-3.05c-1.08.72-2.45 1.16-4.05 1.16-3.12 0-5.77-2.11-6.72-4.96H1.29v3.14C3.26 21.3 7.31 24 12 24Z"
                    />
                    <path
                      fill="#FBBC05"
                      d="M5.28 14.24c-.24-.72-.38-1.49-.38-2.24s.14-1.52.38-2.24V6.62H1.29C.47 8.24 0 10.06 0 12s.47 3.76 1.29 5.38l3.99-3.14Z"
                    />
                    <path
                      fill="#EA4335"
                      d="M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C17.95 1.19 15.24 0 12 0 7.31 0 3.26 2.7 1.29 6.62l3.99 3.14c.95-2.85 3.6-4.96 6.72-4.96Z"
                    />
                  </svg>
                )}
                <span>
                  {googleLoading ? 'Redirecting to Google...' : 'Continue with Google'}
                </span>
              </button>

              {portal.allowSignup ? (
                <div className="mt-5 border-t border-slate-100 pt-4 text-center text-xs text-slate-500">
                  {mode === 'signin' ? (
                    <>
                      New to Nestly?{' '}
                      <button
                        type="button"
                        onClick={() => {
                          setMode('signup')
                          setError(null)
                          setInfo(null)
                        }}
                        className="font-semibold text-slate-900 underline underline-offset-2 hover:text-emerald-700"
                      >
                        Create a resident account
                      </button>
                    </>
                  ) : (
                    <>
                      Already have a resident account?{' '}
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
              ) : (
                <div className="mt-5 border-t border-slate-100 pt-4 text-center text-xs text-slate-500">
                  Are you a resident looking to register?{' '}
                  <a
                    href="/login/resident?mode=signup"
                    onClick={(e) => {
                      e.preventDefault()
                      onClearExternalError?.()
                      onSelectEntity('resident', 'signup')
                    }}
                    className="font-semibold text-slate-900 underline underline-offset-2"
                  >
                    Open Resident Sign Up Slide
                  </a>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </section>
  )
}
