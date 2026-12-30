import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  Activity,
  AlertCircle,
  Bell,
  Bot,
  Building2,
  Calendar,
  DoorOpen,
  LayoutDashboard,
  LogOut,
  Megaphone,
  Menu,
  Package,
  ShieldAlert,
  ShieldCheck,
  ShoppingBasket,
  User,
  Wrench,
  X,
} from 'lucide-react'
import { AgentConciergePanel } from './components/AgentConciergePanel'
import { AIControlCenterPanel } from './components/AIControlCenterPanel'
import { AuthForm, type AuthExternalError } from './components/AuthForm'
import { CommunityInfoPanel } from './components/CommunityInfoPanel'
import { ComplaintForm } from './components/ComplaintForm'
import { ComplaintList } from './components/ComplaintList'
import { EntityLoginHub } from './components/EntityLoginHub'
import { FacilitiesPanel } from './components/FacilitiesPanel'
import { GroceryPanel } from './components/GroceryPanel'
import { MaintenancePanel } from './components/MaintenancePanel'
import { Navbar } from './components/Navbar'
import { NotificationsPanel } from './components/NotificationsPanel'
import { ProfilePanel } from './components/ProfilePanel'
import { ResidentActivityPanel } from './components/ResidentActivityPanel'
import { ResidentDashboardPanel } from './components/ResidentDashboardPanel'
import { SecurityAlertsPanel } from './components/SecurityAlertsPanel'
import { SecurityDashboardPanel } from './components/SecurityDashboardPanel'
import { SecurityDeliveriesPanel } from './components/SecurityDeliveriesPanel'
import { VisitorsPanel } from './components/VisitorsPanel'
import {
  ApiClientError,
  fetchApartments,
  fetchAuditLogs,
  fetchBookings,
  fetchCommunityInfo,
  fetchComplaints,
  fetchCurrentUser,
  fetchDeliveries,
  fetchFacilities,
  fetchFamilyMembers,
  fetchGroceryRequests,
  fetchGroupCampaigns,
  fetchGroupOrders,
  fetchMarketplaceOrders,
  fetchNotifications,
  fetchResidentActivity,
  fetchResidentDashboard,
  fetchSecurityAlerts,
  fetchSecurityDashboard,
  fetchTechnicians,
  fetchVendors,
  fetchVisitors,
  fetchWorkOrders,
  markAllNotificationsRead,
  markNotificationRead,
} from './lib/api'
import {
  ENTITY_ORDER,
  ENTITY_PORTALS,
  parseAuthModeFromSearch,
  parseEntityFromPath,
} from './lib/entityPortals'
import {
  consumePendingOAuthEntity,
  extractOAuthCallbackInfo,
  formatOAuthErrorMessage,
  supabase,
} from './lib/supabase'
import type {
  ApartmentRecord,
  AuditLogEntry,
  Booking,
  CommunityInfoResponse,
  Complaint,
  CurrentUser,
  DeliveryRecord,
  Facility,
  FamilyMember,
  GroceryRequest,
  GroupCampaign,
  GroupOrder,
  MarketplaceOrder,
  NotificationItem,
  ResidentActivityItem,
  ResidentDashboardSummary,
  SecurityAlert,
  SecurityDashboardSummary,
  Technician,
  UserRole,
  Vendor,
  Visitor,
  WorkOrder,
} from './types/nestly'

type TabKey =
  | 'dashboard'
  | 'security_dashboard'
  | 'profile'
  | 'community'
  | 'complaints'
  | 'activity'
  | 'visitors'
  | 'deliveries'
  | 'security_alerts'
  | 'grocery'
  | 'facilities'
  | 'concierge'
  | 'work_orders'
  | 'ai_control'
  | 'notifications'

interface NavItem {
  key: TabKey
  label: string
  icon: typeof LayoutDashboard
}

const ROLE_TABS: Record<UserRole, NavItem[]> = {
  resident: [
    { key: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
    { key: 'profile', label: 'Resident Profile', icon: User },
    { key: 'community', label: 'Community Info', icon: Megaphone },
    { key: 'complaints', label: 'Maintenance', icon: Wrench },
    { key: 'activity', label: 'Resident Activity', icon: Activity },
    { key: 'visitors', label: 'Visitors', icon: DoorOpen },
    { key: 'deliveries', label: 'Deliveries', icon: Package },
    { key: 'grocery', label: 'Grocery & Orders', icon: ShoppingBasket },
    { key: 'facilities', label: 'Facilities', icon: Calendar },
    { key: 'concierge', label: 'AI Concierge', icon: Bot },
    { key: 'notifications', label: 'Notifications', icon: Bell },
  ],
  admin: [
    { key: 'ai_control', label: 'AI Control Center', icon: ShieldCheck },
    { key: 'concierge', label: 'AI Concierge', icon: Bot },
    { key: 'complaints', label: 'Complaints', icon: Wrench },
    { key: 'work_orders', label: 'Maintenance Dispatch', icon: Activity },
    { key: 'security_dashboard', label: 'Security Overview', icon: ShieldCheck },
    { key: 'visitors', label: 'Visitors', icon: DoorOpen },
    { key: 'deliveries', label: 'Deliveries', icon: Package },
    { key: 'security_alerts', label: 'Security Alerts', icon: ShieldAlert },
    { key: 'community', label: 'Community Info', icon: Megaphone },
    { key: 'grocery', label: 'Grocery & Orders', icon: ShoppingBasket },
    { key: 'facilities', label: 'Facilities', icon: Calendar },
    { key: 'notifications', label: 'Notifications & Audit', icon: Bell },
    { key: 'profile', label: 'Profile', icon: User },
  ],
  security: [
    { key: 'security_dashboard', label: 'Security Dashboard', icon: ShieldCheck },
    { key: 'visitors', label: 'Visitor Gate', icon: DoorOpen },
    { key: 'deliveries', label: 'Deliveries', icon: Package },
    { key: 'security_alerts', label: 'Security Alerts', icon: ShieldAlert },
    { key: 'community', label: 'Community Info', icon: Megaphone },
    { key: 'concierge', label: 'AI Concierge', icon: Bot },
    { key: 'notifications', label: 'Notifications', icon: Bell },
    { key: 'profile', label: 'Profile', icon: User },
  ],
  technician: [
    { key: 'work_orders', label: 'Assigned Work Orders', icon: Wrench },
    { key: 'community', label: 'Community Info', icon: Megaphone },
    { key: 'notifications', label: 'Notifications', icon: Bell },
    { key: 'profile', label: 'Profile', icon: User },
  ],
}

export function App() {
  const [accessToken, setAccessToken] = useState<string | null>(null)
  const [authReady, setAuthReady] = useState(false)
  const [user, setUser] = useState<CurrentUser | null>(null)
  const [profileError, setProfileError] = useState<string | null>(null)
  const [loadingProfile, setLoadingProfile] = useState(false)
  const [signingOut, setSigningOut] = useState(false)
  const [activeTab, setActiveTab] = useState<TabKey>('dashboard')
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)
  const [bellOpen, setBellOpen] = useState(false)
  const [loginEntity, setLoginEntity] = useState<UserRole | null>(() =>
    parseEntityFromPath(window.location.pathname),
  )
  const [loginMode, setLoginMode] = useState<'signin' | 'signup'>(() =>
    parseAuthModeFromSearch(window.location.search),
  )
  const [slideDirection, setSlideDirection] = useState<'forward' | 'backward'>('forward')
  const [authMismatchError, setAuthMismatchError] = useState<AuthExternalError | null>(null)
  const [oauthInProgress, setOauthInProgress] = useState(() =>
    extractOAuthCallbackInfo(window.location.href).isCallbackPath,
  )
  const loginEntityRef = useRef<UserRole | null>(loginEntity)
  loginEntityRef.current = loginEntity

  const [apartments, setApartments] = useState<ApartmentRecord[]>([])
  const [complaints, setComplaints] = useState<Complaint[]>([])
  const [technicians, setTechnicians] = useState<Technician[]>([])
  const [workOrders, setWorkOrders] = useState<WorkOrder[]>([])
  const [visitors, setVisitors] = useState<Visitor[]>([])
  const [groceryRequests, setGroceryRequests] = useState<GroceryRequest[]>([])
  const [marketplaceOrders, setMarketplaceOrders] = useState<MarketplaceOrder[]>([])
  const [groupCampaigns, setGroupCampaigns] = useState<GroupCampaign[]>([])
  const [vendors, setVendors] = useState<Vendor[]>([])
  const [groupOrders, setGroupOrders] = useState<GroupOrder[]>([])
  const [facilities, setFacilities] = useState<Facility[]>([])
  const [bookings, setBookings] = useState<Booking[]>([])
  const [notifications, setNotifications] = useState<NotificationItem[]>([])
  const [unreadCount, setUnreadCount] = useState(0)
  const [auditLogs, setAuditLogs] = useState<AuditLogEntry[]>([])

  const [residentDashboard, setResidentDashboard] = useState<ResidentDashboardSummary | null>(null)
  const [familyMembers, setFamilyMembers] = useState<FamilyMember[]>([])
  const [residentActivity, setResidentActivity] = useState<ResidentActivityItem[]>([])
  const [communityInfo, setCommunityInfo] = useState<CommunityInfoResponse | null>(null)
  const [securityDashboard, setSecurityDashboard] = useState<SecurityDashboardSummary | null>(null)
  const [deliveries, setDeliveries] = useState<DeliveryRecord[]>([])
  const [securityAlerts, setSecurityAlerts] = useState<SecurityAlert[]>([])

  const [loadingDomain, setLoadingDomain] = useState(false)
  const [domainError, setDomainError] = useState<string | null>(null)

  useEffect(() => {
    if (!supabase) {
      setAuthReady(true)
      return
    }
    const client = supabase
    let active = true
    const callbackInfo = extractOAuthCallbackInfo(window.location.href)

    void client.auth.getSession().then(({ data, error }) => {
      if (!active) return

      if (callbackInfo.error || callbackInfo.errorDescription || callbackInfo.errorCode) {
        const targetRole =
          consumePendingOAuthEntity() ??
          parseEntityFromPath(window.location.pathname)
        const targetPath = targetRole ? ENTITY_PORTALS[targetRole].path : '/'
        window.history.replaceState(null, '', targetPath)
        loginEntityRef.current = targetRole
        setLoginEntity(targetRole)
        setLoginMode('signin')
        setAuthMismatchError({
          message: formatOAuthErrorMessage(callbackInfo),
        })
        setAccessToken(data.session?.access_token ?? null)
        setOauthInProgress(false)
        setAuthReady(true)
        return
      }

      if (error) {
        const targetRole =
          consumePendingOAuthEntity() ??
          parseEntityFromPath(window.location.pathname)
        if (callbackInfo.isCallbackPath) {
          window.history.replaceState(
            null,
            '',
            targetRole ? ENTITY_PORTALS[targetRole].path : '/',
          )
        }
        loginEntityRef.current = targetRole
        setLoginEntity(targetRole)
        setAuthMismatchError({
          message: error.message || 'Unable to verify Google authentication session.',
        })
        setAccessToken(null)
        setOauthInProgress(false)
        setAuthReady(true)
        return
      }

      if (data.session?.access_token) {
        const pendingRole = consumePendingOAuthEntity()
        if (pendingRole) {
          loginEntityRef.current = pendingRole
          setLoginEntity(pendingRole)
        }
        if (callbackInfo.isCallbackPath) {
          window.history.replaceState(null, '', '/')
        }
        setAccessToken(data.session.access_token)
        setOauthInProgress(false)
        setAuthReady(true)
        return
      }

      if (callbackInfo.isCallbackPath || callbackInfo.code) {
        const targetRole =
          consumePendingOAuthEntity() ??
          parseEntityFromPath(window.location.pathname)
        window.history.replaceState(
          null,
          '',
          targetRole ? ENTITY_PORTALS[targetRole].path : '/',
        )
        loginEntityRef.current = targetRole
        setLoginEntity(targetRole)
        setLoginMode('signin')
        if (callbackInfo.code) {
          setAuthMismatchError({
            message: 'Google sign-in session could not be completed. Please try again.',
          })
        }
      }

      setAccessToken(null)
      setOauthInProgress(false)
      setAuthReady(true)
    })

    const { data: listener } = client.auth.onAuthStateChange((_event, session) => {
      setAccessToken(session?.access_token ?? null)
      if (!session) {
        setUser(null)
        setComplaints([])
        setVisitors([])
        setWorkOrders([])
        setGroceryRequests([])
        setMarketplaceOrders([])
        setGroupCampaigns([])
        setGroupOrders([])
        setBookings([])
        setNotifications([])
        setUnreadCount(0)
        setResidentDashboard(null)
        setFamilyMembers([])
        setResidentActivity([])
        setCommunityInfo(null)
        setSecurityDashboard(null)
        setDeliveries([])
        setSecurityAlerts([])
        setProfileError(null)
      }
    })
    return () => {
      active = false
      listener.subscription.unsubscribe()
    }
  }, [])

  useEffect(() => {
    const handlePopState = () => {
      setLoginEntity(parseEntityFromPath(window.location.pathname))
      setLoginMode(parseAuthModeFromSearch(window.location.search))
      setAuthMismatchError(null)
    }
    window.addEventListener('popstate', handlePopState)
    return () => window.removeEventListener('popstate', handlePopState)
  }, [])

  const navigateLoginRoute = useCallback(
    (role: UserRole | null, mode: 'signin' | 'signup' = 'signin') => {
      if (role && loginEntityRef.current) {
        const currentIdx = ENTITY_ORDER.indexOf(loginEntityRef.current)
        const nextIdx = ENTITY_ORDER.indexOf(role)
        const isWrapBackward = currentIdx === 0 && nextIdx === ENTITY_ORDER.length - 1
        const isWrapForward = currentIdx === ENTITY_ORDER.length - 1 && nextIdx === 0
        if (isWrapBackward) {
          setSlideDirection('backward')
        } else if (isWrapForward) {
          setSlideDirection('forward')
        } else {
          setSlideDirection(nextIdx < currentIdx ? 'backward' : 'forward')
        }
      } else {
        setSlideDirection('forward')
      }
      const nextPath = role ? ENTITY_PORTALS[role].path : '/'
      const nextUrl = role && mode === 'signup' ? `${nextPath}?mode=signup` : nextPath
      if (window.location.pathname + window.location.search !== nextUrl) {
        window.history.pushState(null, '', nextUrl)
      }
      setLoginEntity(role)
      setLoginMode(mode)
      setAuthMismatchError(null)
    },
    [],
  )

  const refreshRoleData = useCallback(async (token: string, actor: CurrentUser) => {
    setLoadingDomain(true)
    setDomainError(null)
    try {
      const tasks: Promise<unknown>[] = [
        fetchCommunityInfo(token).then(setCommunityInfo),
        fetchNotifications(token).then((r) => {
          setNotifications(r.items)
          setUnreadCount(r.unread_count)
        }),
      ]

      if (actor.role === 'resident') {
        tasks.push(fetchResidentDashboard(token).then(setResidentDashboard))
        tasks.push(fetchFamilyMembers(token).then(setFamilyMembers))
        tasks.push(fetchResidentActivity(token).then(setResidentActivity))
      }
      if (actor.role === 'resident' || actor.role === 'admin' || actor.role === 'security') {
        tasks.push(fetchApartments(token).then(setApartments))
        tasks.push(fetchVisitors(token).then((r) => setVisitors(r.items)))
        tasks.push(fetchDeliveries(token).then(setDeliveries))
      }
      if (actor.role === 'security' || actor.role === 'admin') {
        tasks.push(fetchSecurityDashboard(token).then(setSecurityDashboard))
        tasks.push(fetchSecurityAlerts(token).then(setSecurityAlerts))
      }
      if (actor.role === 'resident' || actor.role === 'admin') {
        tasks.push(fetchComplaints(token).then((r) => setComplaints(r.items)))
        tasks.push(fetchGroceryRequests(token).then((r) => setGroceryRequests(r.items)))
        tasks.push(fetchMarketplaceOrders(token).then(setMarketplaceOrders))
        tasks.push(fetchGroupCampaigns(token).then(setGroupCampaigns))
        tasks.push(fetchVendors(token).then(setVendors))
        tasks.push(fetchGroupOrders(token).then(setGroupOrders))
        tasks.push(fetchFacilities(token, actor.role === 'admin').then(setFacilities))
        tasks.push(fetchBookings(token).then((r) => setBookings(r.items)))
      }
      if (actor.role === 'admin' || actor.role === 'technician') {
        tasks.push(fetchTechnicians(token).then(setTechnicians))
        tasks.push(fetchWorkOrders(token).then((r) => setWorkOrders(r.items)))
      }
      if (actor.role === 'admin') {
        tasks.push(fetchAuditLogs(token).then(setAuditLogs))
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
            : 'Some workspace data could not be loaded. Run supabase/setup.sql in Supabase SQL Editor.',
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
        const expectedEntity = loginEntityRef.current
        const profile = await fetchCurrentUser(token)
        if (expectedEntity && profile.role !== expectedEntity) {
          setUser(null)
          const portalPath = ENTITY_PORTALS[expectedEntity].path
          if (window.location.pathname !== portalPath) {
            window.history.replaceState(null, '', portalPath)
          }
          setAuthMismatchError({
            message: `This account has the "${profile.role}" role and cannot sign in through the ${ENTITY_PORTALS[expectedEntity].portalTitle}.`,
            actualRole: profile.role,
          })
          await supabase?.auth.signOut()
          return
        }
        setAuthMismatchError(null)
        if (window.location.pathname !== '/') {
          window.history.replaceState(null, '', '/')
        }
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

  // Subscribe to Supabase Realtime notifications for the signed-in user
  useEffect(() => {
    const client = supabase
    if (!client || !user || !accessToken) return
    const channel = client
      .channel(`nestly-notifs-${user.id}`)
      .on(
        'postgres_changes',
        {
          event: 'INSERT',
          schema: 'public',
          table: 'notifications',
          filter: `recipient_id=eq.${user.id}`,
        },
        (payload) => {
          void fetchNotifications(accessToken).then((r) => {
            setNotifications(r.items)
            setUnreadCount(r.unread_count)
          })
          const row = payload.new as { title?: string; body?: string } | undefined
          if (
            row?.title &&
            typeof window !== 'undefined' &&
            'Notification' in window &&
            window.Notification.permission === 'granted'
          ) {
            try {
              new window.Notification(row.title, { body: row.body ?? '' })
            } catch {
              // ignore push notification restrictions
            }
          }
        },
      )
      .subscribe()

    return () => {
      void client.removeChannel(channel)
    }
  }, [user, accessToken])

  async function handleSignOut() {
    if (!supabase) return
    const previousRole = user?.role ?? loginEntity
    setSigningOut(true)
    try {
      await supabase.auth.signOut()
      navigateLoginRoute(previousRole ?? null, 'signin')
    } finally {
      setSigningOut(false)
    }
  }

  const tabs = useMemo(() => (user ? ROLE_TABS[user.role] : []), [user])
  const currentTabMeta = tabs.find((t) => t.key === activeTab) ?? tabs[0]

  if (!authReady) {
    return (
      <div className="min-h-screen bg-slate-50">
        <Navbar user={null} onSignOut={handleSignOut} signingOut={signingOut} />
        <div className="py-20 text-center text-sm text-slate-500">
          {oauthInProgress ? 'Completing Google sign-in...' : 'Checking session...'}
        </div>
      </div>
    )
  }

  if (!accessToken) {
    const isOpeningPage = !loginEntity
    return (
      <div
        className={
          isOpeningPage
            ? 'min-h-screen bg-black text-white'
            : 'min-h-screen bg-slate-50 text-slate-900'
        }
      >
        <Navbar
          user={null}
          variant={isOpeningPage ? 'dark' : 'light'}
          onSignOut={handleSignOut}
          signingOut={signingOut}
        />
        <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
          {loginEntity ? (
            <AuthForm
              entity={loginEntity}
              initialMode={loginMode}
              slideDirection={slideDirection}
              externalError={authMismatchError}
              onBackToHub={() => navigateLoginRoute(null)}
              onSelectEntity={(role, mode = 'signin') => navigateLoginRoute(role, mode)}
              onClearExternalError={() => setAuthMismatchError(null)}
            />
          ) : (
            <EntityLoginHub
              externalError={authMismatchError?.message ?? null}
              onClearExternalError={() => setAuthMismatchError(null)}
              onSelectEntity={(role, mode = 'signin') => navigateLoginRoute(role, mode)}
            />
          )}
        </main>
      </div>
    )
  }

  if (loadingProfile && !user) {
    return (
      <div className="min-h-screen bg-slate-50">
        <Navbar user={null} onSignOut={handleSignOut} signingOut={signingOut} />
        <div className="px-4 py-20 text-center">
          <p className="text-sm font-medium text-slate-700">
            Verifying identity and role with FastAPI...
          </p>
          <p className="mt-1.5 text-xs text-slate-500">
            First request after idle on Render free tier may take up to 30–50 seconds.
          </p>
        </div>
      </div>
    )
  }

  if (profileError || !user) {
    const isTokenIssue = /token|session|expired|unauthorized/i.test(profileError ?? '')
    return (
      <div className="min-h-screen bg-slate-50">
        <Navbar user={null} onSignOut={handleSignOut} signingOut={signingOut} />
        <main className="mx-auto max-w-lg px-4 py-12">
          <div className="rounded-2xl border border-rose-200 bg-white p-6 shadow-sm">
            <div className="flex items-start gap-3 text-rose-700">
              <AlertCircle className="mt-0.5 h-5 w-5 shrink-0" />
              <div>
                <h2 className="text-sm font-semibold">Unable to load your Nestly profile</h2>
                <p className="mt-1 text-sm">{profileError ?? 'Profile unavailable.'}</p>
                {isTokenIssue && (
                  <p className="mt-2 rounded-lg bg-rose-50 px-3 py-2 text-xs text-rose-700">
                    Your saved browser token expired or belongs to an earlier session. Click{' '}
                    <strong>Sign out &amp; Sign in again</strong> to refresh your session.
                  </p>
                )}
                <div className="mt-4 flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => void loadWorkspace(accessToken)}
                    className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    Retry
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleSignOut()}
                    className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
                  >
                    Sign out &amp; Sign in again
                  </button>
                </div>
              </div>
            </div>
          </div>
        </main>
      </div>
    )
  }

  const navigateTo = (tab: string) => {
    if (tabs.some((t) => t.key === tab)) {
      setActiveTab(tab as TabKey)
    }
    setMobileMenuOpen(false)
  }

  const renderSidebarContent = () => (
    <div className="flex h-full flex-col justify-between bg-white">
      <div>
        <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-slate-900 text-white shadow-xs">
              <Building2 className="h-5 w-5" />
            </div>
            <div>
              <span className="text-base font-bold tracking-tight text-slate-900">Nestly</span>
              <p className="text-[11px] text-slate-500 capitalize">{user.role} Portal</p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setMobileMenuOpen(false)}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 lg:hidden"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="space-y-1 p-3">
          {tabs.map((tab) => {
            const Icon = tab.icon
            const active = activeTab === tab.key
            return (
              <button
                key={tab.key}
                type="button"
                onClick={() => navigateTo(tab.key)}
                className={`flex w-full items-center justify-between rounded-xl px-3.5 py-2.5 text-xs font-medium transition ${active
                  ? 'bg-slate-900 text-white shadow-xs'
                  : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                  }`}
              >
                <span className="flex items-center gap-2.5">
                  <Icon className="h-4 w-4 shrink-0" />
                  {tab.label}
                </span>
                {tab.key === 'notifications' && unreadCount > 0 && (
                  <span
                    className={`rounded-full px-1.5 py-0.5 text-[10px] font-semibold ${active ? 'bg-white text-slate-900' : 'bg-indigo-600 text-white'
                      }`}
                  >
                    {unreadCount}
                  </span>
                )}
              </button>
            )
          })}
        </nav>
      </div>

      <div className="border-t border-slate-100 p-4">
        <div className="flex items-center gap-3 rounded-xl bg-slate-50 p-3">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center overflow-hidden rounded-lg bg-slate-900 text-xs font-bold text-white">
            {user.avatar_url ? (
              <img src={user.avatar_url} alt={user.display_name} className="h-full w-full object-cover" />
            ) : (
              user.display_name.slice(0, 2).toUpperCase()
            )}
          </div>
          <div className="min-w-0 flex-1">
            <p className="truncate text-xs font-semibold text-slate-900">{user.display_name}</p>
            <p className="truncate text-[11px] text-slate-500">
              {user.apartments[0]
                ? `Block ${user.apartments[0].block} · ${user.apartments[0].unit_number}`
                : user.email}
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => void handleSignOut()}
          disabled={signingOut}
          className="mt-2.5 flex w-full items-center justify-center gap-1.5 rounded-xl border border-slate-200 bg-white py-2 text-xs font-medium text-slate-700 transition hover:bg-slate-50 disabled:opacity-50"
        >
          <LogOut className="h-3.5 w-3.5" />
          {signingOut ? 'Signing out...' : 'Sign out'}
        </button>
      </div>
    </div>
  )

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 border-r border-slate-200 bg-white lg:block">
        <div className="sticky top-0 h-screen overflow-y-auto">{renderSidebarContent()}</div>
      </aside>

      {/* Mobile Slide-Over Drawer */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-900/50"
            onClick={() => setMobileMenuOpen(false)}
          />
          <aside className="relative z-10 h-full w-72 max-w-[85vw] border-r border-slate-200 bg-white shadow-xl">
            {renderSidebarContent()}
          </aside>
        </div>
      )}

      {/* Main Content Shell */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex items-center justify-between border-b border-slate-200 bg-white/95 px-4 py-3 backdrop-blur-xs sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              className="rounded-lg border border-slate-200 p-2 text-slate-700 hover:bg-slate-50 lg:hidden"
              aria-label="Open navigation"
            >
              <Menu className="h-4 w-4" />
            </button>
            <div>
              <h2 className="text-sm font-semibold text-slate-900">
                {currentTabMeta?.label ?? 'Nestly'}
              </h2>
              <p className="text-[11px] text-slate-500">
                {user.apartments[0]
                  ? `Block ${user.apartments[0].block} · Unit ${user.apartments[0].unit_number}${user.apartments[0].floor_number
                    ? ` · Floor ${user.apartments[0].floor_number}`
                    : ''
                  }`
                  : 'Nestly Astute Community Agent'}
              </p>
            </div>
          </div>

          <div className="relative flex items-center gap-2.5">
            <button
              type="button"
              onClick={() => setBellOpen((prev) => !prev)}
              className="relative inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
              aria-label="Toggle notifications menu"
            >
              <Bell className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Alerts</span>
              {unreadCount > 0 && (
                <span className="rounded-full bg-indigo-600 px-1.5 py-0.2 text-[10px] font-semibold text-white">
                  {unreadCount}
                </span>
              )}
            </button>

            {bellOpen && (
              <div className="absolute right-0 top-11 z-50 w-80 max-w-[90vw] rounded-2xl border border-slate-200 bg-white p-3 shadow-xl">
                <div className="flex items-center justify-between border-b border-slate-100 pb-2">
                  <span className="text-xs font-semibold text-slate-900">
                    Notifications ({unreadCount} unread)
                  </span>
                  {unreadCount > 0 && (
                    <button
                      type="button"
                      onClick={() => {
                        void markAllNotificationsRead(accessToken).then(() =>
                          refreshRoleData(accessToken, user),
                        )
                      }}
                      className="text-[11px] font-medium text-indigo-600 hover:underline"
                    >
                      Mark all read
                    </button>
                  )}
                </div>
                <div className="mt-2 max-h-72 space-y-1.5 overflow-y-auto">
                  {notifications.length === 0 ? (
                    <p className="py-6 text-center text-xs text-slate-400">
                      No notifications yet.
                    </p>
                  ) : (
                    notifications.slice(0, 6).map((n) => (
                      <div
                        key={n.id}
                        onClick={() => {
                          if (!n.read_at) {
                            void markNotificationRead(accessToken, n.id).then(() =>
                              refreshRoleData(accessToken, user),
                            )
                          }
                          setBellOpen(false)
                          if (n.deep_link) navigateTo(n.deep_link)
                          else navigateTo('notifications')
                        }}
                        className={`cursor-pointer rounded-xl border p-2.5 text-xs transition hover:bg-slate-50 ${n.read_at
                          ? 'border-slate-100 bg-white'
                          : 'border-indigo-200 bg-indigo-50/40'
                          }`}
                      >
                        <div className="flex items-center justify-between gap-1">
                          <span className="truncate font-semibold text-slate-900">{n.title}</span>
                          {!n.read_at && (
                            <span className="h-2 w-2 shrink-0 rounded-full bg-indigo-600" />
                          )}
                        </div>
                        <p className="mt-0.5 line-clamp-2 text-[11px] text-slate-600">{n.body}</p>
                      </div>
                    ))
                  )}
                </div>
                <button
                  type="button"
                  onClick={() => {
                    setBellOpen(false)
                    navigateTo('notifications')
                  }}
                  className="mt-2 w-full rounded-xl bg-slate-900 py-1.5 text-center text-xs font-medium text-white hover:bg-slate-800"
                >
                  Open Notification Center
                </button>
              </div>
            )}
          </div>
        </header>

        <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 sm:px-6">
          {domainError && (
            <div className="mb-6 flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{domainError}</span>
            </div>
          )}

          {activeTab === 'dashboard' && user.role === 'resident' && (
            <ResidentDashboardPanel
              accessToken={accessToken}
              user={user}
              dashboard={residentDashboard}
              loading={loadingDomain}
              error={null}
              onRefresh={() => void refreshRoleData(accessToken, user)}
              onNavigate={navigateTo}
              onUserUpdated={(updated) => {
                setUser(updated)
                void refreshRoleData(accessToken, updated)
              }}
            />
          )}

          {activeTab === 'ai_control' && user.role === 'admin' && (
            <AIControlCenterPanel
              accessToken={accessToken}
              user={user}
              onRefreshParent={() => void refreshRoleData(accessToken, user)}
            />
          )}

          {activeTab === 'security_dashboard' &&
            (user.role === 'security' || user.role === 'admin') && (
              <SecurityDashboardPanel
                accessToken={accessToken}
                user={user}
                dashboard={securityDashboard}
                visitors={visitors}
                loading={loadingDomain}
                onRefresh={() => void refreshRoleData(accessToken, user)}
                onNavigate={navigateTo}
              />
            )}

          {activeTab === 'deliveries' &&
            (user.role === 'resident' || user.role === 'security' || user.role === 'admin') && (
              <SecurityDeliveriesPanel
                accessToken={accessToken}
                user={user}
                apartments={apartments}
                deliveries={deliveries}
                loading={loadingDomain}
                onRefresh={() => void refreshRoleData(accessToken, user)}
              />
            )}

          {activeTab === 'security_alerts' &&
            (user.role === 'security' || user.role === 'admin') && (
              <SecurityAlertsPanel
                accessToken={accessToken}
                alerts={securityAlerts}
                loading={loadingDomain}
                onRefresh={() => void refreshRoleData(accessToken, user)}
              />
            )}

          {activeTab === 'profile' && (
            <ProfilePanel
              accessToken={accessToken}
              user={user}
              familyMembers={familyMembers}
              onUpdated={(updated) => {
                setUser(updated)
                void refreshRoleData(accessToken, updated)
              }}
              onFamilyChanged={() => void refreshRoleData(accessToken, user)}
            />
          )}

          {activeTab === 'community' && (
            <CommunityInfoPanel
              accessToken={accessToken}
              user={user}
              info={communityInfo}
              loading={loadingDomain}
              error={null}
              onRefresh={() => void refreshRoleData(accessToken, user)}
            />
          )}

          {activeTab === 'activity' && user.role === 'resident' && (
            <ResidentActivityPanel
              activity={residentActivity}
              bookings={bookings}
              groceryRequests={groceryRequests}
              groupOrders={groupOrders}
              marketplaceOrders={marketplaceOrders}
              groupCampaigns={groupCampaigns}
              loading={loadingDomain}
              error={null}
              onRefresh={() => void refreshRoleData(accessToken, user)}
            />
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
                  onCreated={() => void refreshRoleData(accessToken, user)}
                  onApartmentLinked={(updated) => {
                    setUser(updated)
                    void refreshRoleData(accessToken, updated)
                  }}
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

          {activeTab === 'work_orders' &&
            (user.role === 'admin' || user.role === 'technician') && (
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
                onUserUpdated={(updated) => {
                  setUser(updated)
                  void refreshRoleData(accessToken, updated)
                }}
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
              onUserUpdated={(updated) => {
                setUser(updated)
                void refreshRoleData(accessToken, updated)
              }}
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
              onNavigate={navigateTo}
            />
          )}
        </main>
      </div>
    </div>
  )
}

export default App
