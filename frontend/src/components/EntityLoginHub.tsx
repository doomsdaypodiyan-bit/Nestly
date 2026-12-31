import { useEffect, useRef, useState } from 'react'
import {
  AlertCircle,
  ArrowRight,
  Check,
  Home,
  Shield,
  ShieldCheck,
  Sparkles,
  Wrench,
} from 'lucide-react'
import { ENTITY_ORDER, ENTITY_PORTALS } from '../lib/entityPortals'
import type { UserRole } from '../types/nestly'
import { GoogleAuthButton } from './GoogleAuthButton'

interface EntityLoginHubProps {
  externalError?: string | null
  onClearExternalError?: () => void
  onSelectEntity: (role: UserRole, mode?: 'signin' | 'signup') => void
}

const ENTITY_ICONS: Record<UserRole, typeof Home> = {
  resident: Home,
  security: ShieldCheck,
  admin: Shield,
  maintenance: Wrench,
}

const ROLE_SUBTITLES: Record<UserRole, string> = {
  resident: 'Apartments, complaints, bookings & groceries',
  security: 'Gate passes, visitor checks & deliveries',
  admin: 'AI Control Center, approvals & dispatch',
  maintenance: 'Assigned maintenance & repair tickets',
}

const DARK_ICON_BADGE: Record<UserRole, string> = {
  resident: 'border-emerald-500/35 bg-emerald-500/15 text-emerald-300',
  security: 'border-amber-500/35 bg-amber-500/15 text-amber-300',
  admin: 'border-indigo-500/35 bg-indigo-500/15 text-indigo-300',
  maintenance: 'border-sky-500/35 bg-sky-500/15 text-sky-300',
}

const DARK_CARD_HOVER: Record<UserRole, string> = {
  resident:
    'hover:border-emerald-400/50 hover:bg-zinc-900 hover:shadow-lg hover:shadow-emerald-950/40 focus-visible:outline-emerald-400',
  security:
    'hover:border-amber-400/50 hover:bg-zinc-900 hover:shadow-lg hover:shadow-amber-950/40 focus-visible:outline-amber-400',
  admin:
    'hover:border-indigo-400/50 hover:bg-zinc-900 hover:shadow-lg hover:shadow-indigo-950/40 focus-visible:outline-indigo-400',
  maintenance:
    'hover:border-sky-400/50 hover:bg-zinc-900 hover:shadow-lg hover:shadow-sky-950/40 focus-visible:outline-sky-400',
}

const DARK_CARD_SELECTED: Record<UserRole, string> = {
  resident:
    'border-emerald-400 bg-emerald-950/40 ring-2 ring-emerald-400/35 shadow-lg shadow-emerald-950/60',
  security:
    'border-amber-400 bg-amber-950/40 ring-2 ring-amber-400/35 shadow-lg shadow-amber-950/60',
  admin:
    'border-indigo-400 bg-indigo-950/40 ring-2 ring-indigo-400/35 shadow-lg shadow-indigo-950/60',
  maintenance:
    'border-sky-400 bg-sky-950/40 ring-2 ring-sky-400/35 shadow-lg shadow-sky-950/60',
}

const DARK_SELECTED_PILL: Record<UserRole, string> = {
  resident: 'border-emerald-400/40 bg-emerald-500/20 text-emerald-200',
  security: 'border-amber-400/40 bg-amber-500/20 text-amber-200',
  admin: 'border-indigo-400/40 bg-indigo-500/20 text-indigo-200',
  maintenance: 'border-sky-400/40 bg-sky-500/20 text-sky-200',
}

export function EntityLoginHub({
  externalError = null,
  onClearExternalError,
  onSelectEntity,
}: EntityLoginHubProps) {
  const [selectingRole, setSelectingRole] = useState<UserRole | null>(null)
  const [googleError, setGoogleError] = useState<string | null>(null)
  const timerRef = useRef<number | null>(null)

  useEffect(() => {
    return () => {
      if (timerRef.current !== null) {
        window.clearTimeout(timerRef.current)
      }
    }
  }, [])

  function handleRoleClick(role: UserRole) {
    if (selectingRole) return
    setGoogleError(null)
    onClearExternalError?.()
    setSelectingRole(role)
    const prefersReducedMotion =
      typeof window !== 'undefined' &&
      window.matchMedia?.('(prefers-reduced-motion: reduce)').matches

    if (prefersReducedMotion) {
      onSelectEntity(role, 'signin')
      return
    }

    timerRef.current = window.setTimeout(() => {
      onSelectEntity(role, 'signin')
    }, 220)
  }

  return (
    <section
      aria-label="Select your role"
      className="relative mx-auto flex min-h-[calc(100vh-8rem)] max-w-4xl flex-col justify-center py-6 animate-slide-up"
    >
      {/* Subtle OLED Black Ambient Glows */}
      <div className="pointer-events-none absolute inset-0 overflow-hidden">
        <div className="absolute -top-12 left-1/4 h-72 w-72 rounded-full bg-indigo-500/10 blur-3xl" />
        <div className="absolute right-1/4 bottom-0 h-72 w-72 rounded-full bg-emerald-500/10 blur-3xl" />
      </div>

      <div className="relative overflow-hidden rounded-3xl border border-zinc-800 bg-zinc-950/95 p-6 shadow-2xl sm:p-10">
        <div className="pointer-events-none absolute inset-0 bg-slide-grid opacity-45" />

        <div className="relative">
          <div className="mb-8 text-center">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-zinc-700/80 bg-zinc-900 px-3.5 py-1 text-xs font-semibold text-zinc-200">
              <Sparkles className="h-3.5 w-3.5 text-indigo-400" />
              Astute Community Agent · Role Access
            </span>
            <h1 className="mt-4 text-3xl font-extrabold tracking-tight text-white sm:text-4xl">
              Select your role
            </h1>
            <p className="mt-2 text-sm text-zinc-400 sm:text-base">
              Choose your entity to continue to your sign-in page.
            </p>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            {ENTITY_ORDER.map((role) => {
              const portal = ENTITY_PORTALS[role]
              const Icon = ENTITY_ICONS[role]
              const isSelected = selectingRole === role
              return (
                <button
                  key={role}
                  type="button"
                  onClick={() => handleRoleClick(role)}
                  aria-pressed={isSelected}
                  className={`group flex items-center justify-between gap-4 rounded-2xl border p-5 text-left transition duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 ${isSelected
                    ? DARK_CARD_SELECTED[role]
                    : `border-zinc-800 bg-zinc-900/75 hover:-translate-y-0.5 ${DARK_CARD_HOVER[role]}`
                    }`}
                >
                  <div className="flex items-center gap-4">
                    <div
                      className={`flex h-12 w-12 shrink-0 items-center justify-center rounded-xl border transition ${DARK_ICON_BADGE[role]}`}
                    >
                      <Icon className="h-5 w-5" />
                    </div>
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-[11px] font-semibold text-zinc-500">
                          {portal.slideNumber}
                        </span>
                        <span className="text-base font-bold tracking-tight text-white">
                          {portal.shortLabel}
                        </span>
                        {isSelected && (
                          <span
                            className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-semibold ${DARK_SELECTED_PILL[role]}`}
                          >
                            <Check className="h-3 w-3" />
                            Selected
                          </span>
                        )}
                      </div>
                      <p className="mt-1 text-xs text-zinc-400">{ROLE_SUBTITLES[role]}</p>
                    </div>
                  </div>

                  <ArrowRight
                    className={`h-4 w-4 shrink-0 transition-transform ${isSelected
                      ? `${portal.accentLightTextClass} translate-x-0.5`
                      : 'text-zinc-500 group-hover:translate-x-0.5 group-hover:text-white'
                      }`}
                  />
                </button>
              )
            })}
          </div>

          <div className="mt-6 flex min-h-6 items-center justify-center">
            {selectingRole ? (
              <div
                role="status"
                aria-live="polite"
                className="inline-flex items-center gap-2 rounded-full border border-zinc-700 bg-zinc-900 px-4 py-1.5 text-xs font-semibold text-white"
              >
                <Check
                  className={`h-3.5 w-3.5 ${ENTITY_PORTALS[selectingRole].accentLightTextClass}`}
                />
                <span>
                  Selected role: <strong>{ENTITY_PORTALS[selectingRole].shortLabel}</strong> —
                  opening sign-in page...
                </span>
              </div>
            ) : (
              <p className="text-xs text-zinc-500">
                Server-verified role isolation powered by Supabase Auth &amp; FastAPI
              </p>
            )}
          </div>

          <div className="mx-auto mt-6 max-w-sm">
            <div className="mb-4 flex items-center gap-3">
              <div className="h-px flex-1 bg-zinc-800" />
              <span className="text-[11px] font-medium uppercase tracking-wider text-zinc-500">
                or quick sign in
              </span>
              <div className="h-px flex-1 bg-zinc-800" />
            </div>

            {(googleError ?? externalError) && (
              <div
                role="alert"
                className="mb-3 flex items-start gap-2 rounded-xl border border-rose-500/30 bg-rose-950/60 p-3 text-xs text-rose-200"
              >
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
                <span>{googleError ?? externalError}</span>
              </div>
            )}

            <GoogleAuthButton
              variant="dark"
              label="Continue with Google"
              pendingRole={null}
              disabled={Boolean(selectingRole)}
              onBeforeStart={() => {
                setGoogleError(null)
                onClearExternalError?.()
              }}
              onError={(message) => setGoogleError(message)}
            />
            <p className="mt-2 text-center text-[11px] text-zinc-500">
              New Google accounts sign in as Resident. Existing staff accounts keep their assigned role.
            </p>
          </div>
        </div>
      </div>
    </section>
  )
}
