import { Building2, LogOut, ShieldCheck } from 'lucide-react'
import type { CurrentUser, UserRole } from '../types/nestly'

interface NavbarProps {
  user: CurrentUser | null
  onSignOut: () => void
  signingOut: boolean
}

const ROLE_BADGE_STYLES: Record<UserRole, string> = {
  resident: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  admin: 'bg-indigo-50 text-indigo-700 border-indigo-200',
  security: 'bg-amber-50 text-amber-700 border-amber-200',
  technician: 'bg-sky-50 text-sky-700 border-sky-200',
}

export function Navbar({ user, onSignOut, signingOut }: NavbarProps) {
  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3.5 sm:px-6">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-slate-900 text-white">
            <Building2 className="h-5 w-5" />
          </div>
          <div>
            <span className="text-lg font-semibold tracking-tight text-slate-900">Nestly</span>
            <p className="text-xs text-slate-500">Smart Residential Community Platform</p>
          </div>
        </div>

        {user && (
          <div className="flex items-center gap-3">
            <div className="hidden text-right sm:block">
              <p className="text-sm font-medium text-slate-900">{user.display_name}</p>
              <p className="text-xs text-slate-500">{user.email ?? 'Authenticated session'}</p>
            </div>
            <span
              className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-medium capitalize ${ROLE_BADGE_STYLES[user.role]}`}
            >
              <ShieldCheck className="h-3.5 w-3.5" />
              {user.role}
            </span>
            <button
              type="button"
              onClick={onSignOut}
              disabled={signingOut}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-50 disabled:opacity-50"
            >
              <LogOut className="h-3.5 w-3.5" />
              {signingOut ? 'Signing out...' : 'Sign out'}
            </button>
          </div>
        )}
      </div>
    </header>
  )
}
