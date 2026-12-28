import { useState } from 'react'
import { Loader2 } from 'lucide-react'
import {
  clearPendingOAuthEntity,
  getOAuthRedirectUrl,
  isSupabaseConfigured,
  savePendingOAuthEntity,
  supabase,
} from '../lib/supabase'
import type { UserRole } from '../types/nestly'

interface GoogleAuthButtonProps {
  variant?: 'light' | 'dark'
  label?: string
  pendingRole?: UserRole | null
  disabled?: boolean
  onBeforeStart?: () => void
  onError: (message: string) => void
}

export function GoogleAuthButton({
  variant = 'light',
  label = 'Continue with Google',
  pendingRole = null,
  disabled = false,
  onBeforeStart,
  onError,
}: GoogleAuthButtonProps) {
  const [loading, setLoading] = useState(false)

  async function handleClick() {
    onBeforeStart?.()

    if (!supabase) {
      onError('Supabase environment variables are not configured in frontend/.env.')
      return
    }

    setLoading(true)
    if (pendingRole) {
      savePendingOAuthEntity(pendingRole)
    } else {
      clearPendingOAuthEntity()
    }

    try {
      const { error } = await supabase.auth.signInWithOAuth({
        provider: 'google',
        options: {
          redirectTo: getOAuthRedirectUrl(),
          queryParams: {
            prompt: 'select_account',
          },
        },
      })
      if (error) {
        clearPendingOAuthEntity()
        onError(error.message)
        setLoading(false)
      }
    } catch (err) {
      clearPendingOAuthEntity()
      onError(err instanceof Error ? err.message : 'Unable to start Google sign-in.')
      setLoading(false)
    }
  }

  const styleClass =
    variant === 'dark'
      ? 'border-zinc-700 bg-zinc-900 text-white hover:border-zinc-500 hover:bg-zinc-800 focus-visible:outline-white'
      : 'border-slate-300 bg-white text-slate-700 hover:bg-slate-50 hover:text-slate-900 focus-visible:outline-slate-900'

  return (
    <button
      type="button"
      onClick={() => void handleClick()}
      disabled={disabled || loading || !isSupabaseConfigured}
      className={`flex w-full items-center justify-center gap-2.5 rounded-xl border px-4 py-2.5 text-sm font-semibold shadow-2xs transition focus-visible:outline-2 focus-visible:outline-offset-2 disabled:cursor-not-allowed disabled:opacity-50 ${styleClass}`}
    >
      {loading ? (
        <Loader2 className="h-4 w-4 animate-spin" />
      ) : (
        <svg aria-hidden="true" className="h-4 w-4 shrink-0" viewBox="0 0 24 24">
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
      <span>{loading ? 'Redirecting to Google...' : label}</span>
    </button>
  )
}
