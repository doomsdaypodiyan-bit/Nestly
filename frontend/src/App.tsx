import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  AlertCircle,
  Bell,
  Bot,
  Calendar,
  DoorOpen,
  Home,
  ShoppingBasket,
  User,
  Wrench,
} from 'lucide-react'
import { AgentConciergePanel } from './components/AgentConciergePanel'
import { AuthForm } from './components/AuthForm'
import { ComplaintForm } from './components/ComplaintForm'
import { ComplaintList } from './components/ComplaintList'
import { FacilitiesPanel } from './components/FacilitiesPanel'
import { GroceryPanel } from './components/GroceryPanel'
import { MaintenancePanel } from './components/MaintenancePanel'
import { Navbar } from './components/Navbar'
import { NotificationsPanel } from './components/NotificationsPanel'
import { ProfilePanel } from './components/ProfilePanel'
import { VisitorsPanel } from './components/VisitorsPanel'
import {
  ApiClientError,
  fetchApartments,
  fetchAuditLogs,
  fetchBookings,
  fetchComplaints,
  fetchCurrentUser,
  fetchFacilities,
  fetchGroceryRequests,
  fetchGroupOrders,
  fetchNotifications,
  fetchTechnicians,
  fetchVendors,
  fetchVisitors,
  fetchWorkOrders,
} from './lib/api'
import { supabase } from './lib/supabase'
import type {
  ApartmentRecord,
  AuditLogEntry,
  Booking,
  Complaint,
  CurrentUser,
  Facility,
  GroceryRequest,
  GroupOrder,
  NotificationItem,
  Technician,
  UserRole,
  Vendor,
  Visitor,
  WorkOrder,
} from './types/nestly'

type TabKey =
  | 'concierge'
  | 'complaints'
  | 'visitors'
  | 'grocery'
  | 'facilities'
  | 'work_orders'
  | 'notifications'
  | 'profile'

const ROLE_TABS: Record<UserRole, { key: TabKey; label: string }[]> = {
  resident: [
    { key: 'concierge', label: 'AI Concierge' },
    { key: 'complaints', label: 'Complaints' },
    { key: 'visitors', label: 'Visitors' },
    { key: 'grocery', label: 'Grocery & Orders' },
    { key: 'facilities', label: 'Facilities' },
    { key: 'notifications', label: 'Notifications' },
    { key: 'profile', label: 'Profile' },
  ],
  admin: [
    { key: 'concierge', label: 'AI Concierge' },
    { key: 'complaints', label: 'Complaints' },
    { key: 'work_orders', label: 'Maintenance Dispatch' },
    { key: 'visitors', label: 'Visitors' },
    { key: 'grocery', label: 'Grocery & Orders' },
    { key: 'facilities', label: 'Facilities' },
    { key: 'notifications', label: 'Notifications & Audit' },
    { key: 'profile', label: 'Profile' },
  ],
  security: [
    { key: 'visitors', label: 'Security Gate' },
    { key: 'concierge', label: 'AI Concierge' },
    { key: 'notifications', label: 'Notifications' },
    { key: 'profile', label: 'Profile' },
  ],
  technician: [
    { key: 'work_orders', label: 'Assigned Work Orders' },
    { key: 'notifications', label: 'Notifications' },
    { key: 'profile', label: 'Profile' },
  ],
}

export function App() {
  const [accessToken, setAccessToken] = useState<string | null>(null)
  const [authReady, setAuthReady] = useState(false)
  const [user, setUser] = useState<CurrentUser | null>(null)
  const [profileError, setProfileError] = useState<string | null>(null)
  const [loadingProfile, setLoadingProfile] = useState(false)
  const [signingOut, setSigningOut] = useState(false)
  const [activeTab, setActiveTab] = useState<TabKey>('complaints')

  const [apartments, setApartments] = useState<ApartmentRecord[]>([])
  const [complaints, setComplaints] = useState<Complaint[]>([])
  const [technicians, setTechnicians] = useState<Technician[]>([])
  const [workOrders, setWorkOrders] = useState<WorkOrder[]>([])
  const [visitors, setVisitors] = useState<Visitor[]>([])
  const [groceryRequests, setGroceryRequests] = useState<GroceryRequest[]>([])
  const [vendors, setVendors] = useState<Vendor[]>([])
  const [groupOrders, setGroupOrders] = useState<GroupOrder[]>([])
  const [facilities, setFacilities] = useState<Facility[]>([])
  const [bookings, setBookings] = useState<Booking[]>([])
  const [notifications, setNotifications] = useState<NotificationItem[]>([])
  const [unreadCount, setUnreadCount] = useState(0)
  const [auditLogs, setAuditLogs] = useState<AuditLogEntry[]>([])

  const [loadingDomain, setLoadingDomain] = useState(false)
  const [domainError, setDomainError] = useState<string | null>(null)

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
        setVisitors([])
        setWorkOrders([])
        setGroceryRequests([])
        setGroupOrders([])
        setBookings([])
        setProfileError(null)
      }
    })
    return () => {
      listener.subscription.unsubscribe()
    }
  }, [])

  const refreshRoleData = useCallback(async (token: string, actor: CurrentUser) => {
    setLoadingDomain(true)
    setDomainError(null)
    try {
      const tasks: Promise<unknown>[] = []
      if (actor.role === 'resident' || actor.role === 'admin' || actor.role === 'security') {
        tasks.push(fetchApartments(token).then(setApartments))
        tasks.push(fetchVisitors(token).then((r) => setVisitors(r.items)))
      }
      if (actor.role === 'resident' || actor.role === 'admin') {
        tasks.push(fetchComplaints(token).then((r) => setComplaints(r.items)))
        tasks.push(fetchGroceryRequests(token).then((r) => setGroceryRequests(r.items)))
        tasks.push(fetchVendors(token).then(setVendors))
        tasks.push(fetchGroupOrders(token).then(setGroupOrders))
        tasks.push(fetchFacilities(token).then(setFacilities))
        tasks.push(fetchBookings(token).then((r) => setBookings(r.items)))
      }
      if (actor.role === 'admin' || actor.role === 'technician') {
        tasks.push(fetchTechnicians(token).then(setTechnicians))
        tasks.push(fetchWorkOrders(token).then((r) => setWorkOrders(r.items)))
      }
      tasks.push(
        fetchNotifications(token)
          .then((r) => {
            setNotifications(r.items)
            setUnreadCount(r.unread_count)
          })
          .catch(() => {
            setNotifications([])
            setUnreadCount(0)
          }),
      )
      if (actor.role === 'admin') {
        tasks.push(
          fetchAuditLogs(token)
            .then(setAuditLogs)
            .catch(() => setAuditLogs([])),
        )
      }
      const results = await Promise.allSettled(tasks)
      const firstRejected = results.find(
        (res): res is PromiseRejectedResult => res.status === 'rejected',
      )
      if (firstRejected) {
        const err = firstRejected.reason
        setDomainError(
          err instanceof ApiClientError
            ? err.message
            : 'Some workspace data could not be loaded. Run supabase/apply_week2_to_week7.sql in Supabase SQL Editor.',
        )
      }
    } finally {
      setLoadingDomain(false)
    }
  }, [])

  const loadWorkspace = useCallback(
    async (token: string) => {
      setLoadingProfile(true)
      setProfileError(null)
      try {
        const profile = await fetchCurrentUser(token)
        setUser(profile)
        const defaultTab = ROLE_TABS[profile.role][0].key
        setActiveTab((prev) =>
          ROLE_TABS[profile.role].some((t) => t.key === prev) ? prev : defaultTab,
        )
        await refreshRoleData(token, profile)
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
    },
    [refreshRoleData],
  )

  useEffect(() => {
    if (accessToken) {
      void loadWorkspace(accessToken)
    }
  }, [accessToken, loadWorkspace])

  async function handleSignOut() {
    if (!supabase) return
    setSigningOut(true)
    try {
      await supabase.auth.signOut()
    } finally {
      setSigningOut(false)
    }
  }

  const tabs = useMemo(() => (user ? ROLE_TABS[user.role] : []), [user])

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar
        user={user}
        unreadCount={unreadCount}
        onOpenNotifications={user ? () => setActiveTab('notifications') : undefined}
        onSignOut={handleSignOut}
        signingOut={signingOut}
      />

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
                    onClick={() => void loadWorkspace(accessToken)}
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
                    Role:{' '}
                    <span className="font-medium capitalize text-slate-800">{user.role}</span> ·
                    Multi-Agent Community Platform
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

              {(user.role === 'resident' || user.role === 'admin') && (
                <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
                  <div className="rounded-xl border border-slate-100 bg-slate-50 p-3">
                    <div className="flex items-center gap-1.5 text-xs text-slate-500">
                      <Wrench className="h-3.5 w-3.5" /> Complaints
                    </div>
                    <p className="mt-1 text-xl font-semibold text-slate-900">{complaints.length}</p>
                  </div>
                  <div className="rounded-xl border border-slate-100 bg-slate-50 p-3">
                    <div className="flex items-center gap-1.5 text-xs text-slate-500">
                      <DoorOpen className="h-3.5 w-3.5" /> Visitors
                    </div>
                    <p className="mt-1 text-xl font-semibold text-slate-900">{visitors.length}</p>
                  </div>
                  <div className="rounded-xl border border-slate-100 bg-slate-50 p-3">
                    <div className="flex items-center gap-1.5 text-xs text-slate-500">
                      <ShoppingBasket className="h-3.5 w-3.5" /> Grocery &amp; Orders
                    </div>
                    <p className="mt-1 text-xl font-semibold text-slate-900">
                      {groceryRequests.length + groupOrders.length}
                    </p>
                  </div>
                  <div className="rounded-xl border border-slate-100 bg-slate-50 p-3">
                    <div className="flex items-center gap-1.5 text-xs text-slate-500">
                      <Calendar className="h-3.5 w-3.5" /> Bookings
                    </div>
                    <p className="mt-1 text-xl font-semibold text-slate-900">
                      {bookings.filter((b) => b.status === 'confirmed').length}
                    </p>
                  </div>
                </div>
              )}

              <nav className="mt-5 flex flex-wrap gap-2 border-t border-slate-100 pt-4">
                {tabs.map((tab) => (
                  <button
                    key={tab.key}
                    type="button"
                    onClick={() => setActiveTab(tab.key)}
                    className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-medium transition ${
                      activeTab === tab.key
                        ? 'bg-slate-900 text-white'
                        : 'border border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
                    }`}
                  >
                    {tab.key === 'concierge' && <Bot className="h-3.5 w-3.5" />}
                    {tab.key === 'notifications' && <Bell className="h-3.5 w-3.5" />}
                    {tab.key === 'profile' && <User className="h-3.5 w-3.5" />}
                    {tab.label}
                  </button>
                ))}
              </nav>
            </section>

            {domainError && (
              <div className="flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{domainError}</span>
              </div>
            )}

            {activeTab === 'concierge' && (
              <AgentConciergePanel
                accessToken={accessToken}
                user={user}
                onWorkflowCompleted={() => void refreshRoleData(accessToken, user)}
              />
            )}

            {activeTab === 'complaints' && (user.role === 'resident' || user.role === 'admin') && (
              <div className="space-y-6">
                {user.role === 'resident' && (
                  <ComplaintForm
                    accessToken={accessToken}
                    apartments={user.apartments}
                    onCreated={(created) => setComplaints((prev) => [created, ...prev])}
                  />
                )}
                <ComplaintList
                  accessToken={accessToken}
                  role={user.role}
                  complaints={complaints}
                  loading={loadingDomain}
                  error={null}
                  onRefresh={() => void refreshRoleData(accessToken, user)}
                />
              </div>
            )}

            {activeTab === 'work_orders' && (user.role === 'admin' || user.role === 'technician') && (
              <MaintenancePanel
                accessToken={accessToken}
                user={user}
                complaints={complaints}
                technicians={technicians}
                workOrders={workOrders}
                loading={loadingDomain}
                error={null}
                onRefresh={() => void refreshRoleData(accessToken, user)}
              />
            )}

            {activeTab === 'visitors' &&
              (user.role === 'resident' || user.role === 'admin' || user.role === 'security') && (
                <VisitorsPanel
                  accessToken={accessToken}
                  user={user}
                  apartments={apartments}
                  visitors={visitors}
                  loading={loadingDomain}
                  error={null}
                  onRefresh={() => void refreshRoleData(accessToken, user)}
                />
              )}

            {activeTab === 'grocery' && (user.role === 'resident' || user.role === 'admin') && (
              <GroceryPanel
                accessToken={accessToken}
                user={user}
                requests={groceryRequests}
                vendors={vendors}
                groupOrders={groupOrders}
                loading={loadingDomain}
                error={null}
                onRefresh={() => void refreshRoleData(accessToken, user)}
              />
            )}

            {activeTab === 'facilities' && (user.role === 'resident' || user.role === 'admin') && (
              <FacilitiesPanel
                accessToken={accessToken}
                user={user}
                facilities={facilities}
                bookings={bookings}
                loading={loadingDomain}
                error={null}
                onRefresh={() => void refreshRoleData(accessToken, user)}
              />
            )}

            {activeTab === 'notifications' && (
              <NotificationsPanel
                accessToken={accessToken}
                user={user}
                notifications={notifications}
                auditLogs={auditLogs}
                loading={loadingDomain}
                onRefresh={() => void refreshRoleData(accessToken, user)}
              />
            )}

            {activeTab === 'profile' && (
              <ProfilePanel
                accessToken={accessToken}
                user={user}
                onUpdated={(updated) => setUser(updated)}
              />
            )}
          </div>
        ) : null}
      </main>
    </div>
  )
}

export default App
