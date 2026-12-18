import { useCallback, useEffect, useState } from 'react'
import { AlertCircle, Home, Shield } from 'lucide-react'
import { AuthForm } from './components/AuthForm'
import { ComplaintForm } from './components/ComplaintForm'
import { ComplaintList } from './components/ComplaintList'
import { Navbar } from './components/Navbar'
import { ApiClientError, fetchComplaints, fetchCurrentUser } from './lib/api'
import { supabase } from './lib/supabase'
import type { Complaint, CurrentUser } from './types/nestly'

export function App() {
  const [accessToken, setAccessToken] = useState<string | null>(null)
  const [authReady, setAuthReady] = useState(false)
  const [user, setUser] = useState<CurrentUser | null>(null)
  const [profileError, setProfileError] = useState<string | null>(null)
  const [loadingProfile, setLoadingProfile] = useState(false)
  const [signingOut, setSigningOut] = useState(false)

  const [complaints, setComplaints] = useState<Complaint[]>([])
  const [loadingComplaints, setLoadingComplaints] = useState(false)
  const [complaintsError, setComplaintsError] = useState<string | null>(null)

  useEffect(() => {
    if (!supabase) {
      setAuthReady(true)
      return
    }

    supabase.auth.getSession().then(({ data }) => {
      setAccessToken(data.session?.access_token ?? null)
      setAuthReady(true)
    })

    const { data: listener } = supabase.auth.onAuthStateChange((_event, session) => {
      setAccessToken(session?.access_token ?? null)
      if (!session) {
        setUser(null)
        setComplaints([])
        setProfileError(null)
      }
    })

    return () => {
      listener.subscription.unsubscribe()
    }
  }, [])

  const loadProfileAndComplaints = useCallback(async (token: string) => {
    setLoadingProfile(true)
    setProfileError(null)
    try {
      const profile = await fetchCurrentUser(token)
      setUser(profile)

      if (profile.role === 'resident' || profile.role === 'admin') {
        setLoadingComplaints(true)
        setComplaintsError(null)
        try {
          const list = await fetchComplaints(token)
          setComplaints(list.items)
        } catch (err) {
          setComplaintsError(
            err instanceof ApiClientError ? err.message : 'Failed to load complaints.',
          )
        } finally {
          setLoadingComplaints(false)
        }
      }
    } catch (err) {
      setUser(null)
      setProfileError(
        err instanceof ApiClientError
          ? err.message
          : `Could not verify session with FastAPI backend (${err instanceof Error ? err.message : 'network error'}).`,
      )
    } finally {
      setLoadingProfile(false)
    }
  }, [])

  useEffect(() => {
    if (accessToken) {
      void loadProfileAndComplaints(accessToken)
    }
  }, [accessToken, loadProfileAndComplaints])

  async function handleRefreshComplaints() {
    if (!accessToken) return
    setLoadingComplaints(true)
    setComplaintsError(null)
    try {
      const list = await fetchComplaints(accessToken)
      setComplaints(list.items)
    } catch (err) {
      setComplaintsError(
        err instanceof ApiClientError ? err.message : 'Failed to refresh complaints.',
      )
    } finally {
      setLoadingComplaints(false)
    }
  }

  async function handleSignOut() {
    if (!supabase) return
    setSigningOut(true)
    try {
      await supabase.auth.signOut()
    } finally {
      setSigningOut(false)
    }
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar user={user} onSignOut={handleSignOut} signingOut={signingOut} />

      <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6">
        {!authReady ? (
          <div className="py-16 text-center text-sm text-slate-500">Checking session...</div>
        ) : !accessToken ? (
          <AuthForm />
        ) : loadingProfile && !user ? (
          <div className="py-16 text-center text-sm text-slate-500">
            Verifying identity and role with FastAPI...
          </div>
        ) : profileError ? (
          <div className="mx-auto max-w-lg rounded-2xl border border-rose-200 bg-white p-6 shadow-sm">
            <div className="flex items-start gap-3 text-rose-700">
              <AlertCircle className="mt-0.5 h-5 w-5 shrink-0" />
              <div>
                <h2 className="text-sm font-semibold">Unable to load your Nestly profile</h2>
                <p className="mt-1 text-sm">{profileError}</p>
                <div className="mt-4 flex gap-2">
                  <button
                    type="button"
                    onClick={() => void loadProfileAndComplaints(accessToken)}
                    className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white"
                  >
                    Retry
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleSignOut()}
                    className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700"
                  >
                    Sign out
                  </button>
                </div>
              </div>
            </div>
          </div>
        ) : user ? (
          <div className="space-y-6">
            <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div>
                  <h1 className="text-lg font-semibold text-slate-900">
                    Welcome back, {user.display_name}
                  </h1>
                  <p className="mt-1 text-sm text-slate-500">
                    Sprint 1 vertical slice · Authenticated role:{' '}
                    <span className="font-medium capitalize text-slate-800">{user.role}</span>
                  </p>
                </div>

                {user.apartments.length > 0 && (
                  <div className="flex flex-wrap gap-2">
                    {user.apartments.map((apt) => (
                      <span
                        key={apt.id}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700"
                      >
                        <Home className="h-3.5 w-3.5 text-slate-500" />
                        Block {apt.block} · Unit {apt.unit_number}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </section>

            {user.role === 'resident' && (
              <>
                <ComplaintForm
                  accessToken={accessToken}
                  apartments={user.apartments}
                  onCreated={(created) => setComplaints((prev) => [created, ...prev])}
                />
                <ComplaintList
                  role={user.role}
                  complaints={complaints}
                  loading={loadingComplaints}
                  error={complaintsError}
                  onRefresh={() => void handleRefreshComplaints()}
                />
              </>
            )}

            {user.role === 'admin' && (
              <ComplaintList
                role={user.role}
                complaints={complaints}
                loading={loadingComplaints}
                error={complaintsError}
                onRefresh={() => void handleRefreshComplaints()}
              />
            )}

            {(user.role === 'security' || user.role === 'technician') && (
              <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
                <div className="flex items-start gap-3">
                  <Shield className="mt-0.5 h-5 w-5 text-slate-700" />
                  <div>
                    <h2 className="text-base font-semibold text-slate-900">
                      {user.role === 'security' ? 'Security Desk' : 'Technician'} workspace
                    </h2>
                    <p className="mt-1 text-sm text-slate-600">
                      Your role is authenticated and enforced server-side. Resident complaint
                      endpoints are intentionally restricted for this role; dedicated{' '}
                      {user.role === 'security' ? 'visitor gate' : 'work-order'} screens arrive in
                      Sprint 2 &amp; Week 4–5.
                    </p>
                  </div>
                </div>
              </section>
            )}
          </div>
        ) : null}
      </main>
    </div>
  )
}

export default App
