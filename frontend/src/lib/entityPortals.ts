import type { UserRole } from '../types/nestly'

export interface EntityBentoTile {
  label: string
  metric: string
  detail: string
}

export interface EntityPortalConfig {
  role: UserRole
  slug: UserRole
  slideNumber: string
  path: string
  shortLabel: string
  portalTitle: string
  loginHeading: string
  heroEyebrow: string
  heroHeadline: string
  tagline: string
  emailPlaceholder: string
  allowSignup: boolean
  provisionNote: string
  highlights: string[]
  bentoCards: EntityBentoTile[]
  badgeClass: string
  stageGradientClass: string
  glowPrimaryClass: string
  glowSecondaryClass: string
  accentTextClass: string
  accentLightTextClass: string
  accentBorderClass: string
  buttonClass: string
  ringClass: string
  pillActiveClass: string
}

export const ENTITY_ORDER: UserRole[] = ['resident', 'security', 'admin', 'maintenance']

export const ENTITY_PORTALS: Record<UserRole, EntityPortalConfig> = {
  resident: {
    role: 'resident',
    slug: 'resident',
    slideNumber: '01',
    path: '/login/resident',
    shortLabel: 'Resident',
    portalTitle: 'Resident Portal',
    loginHeading: 'Resident Sign In',
    heroEyebrow: 'HOMEOWNER & HOUSEHOLD SUITE',
    heroHeadline: 'Your smart apartment life in one place.',
    tagline:
      'Manage your household profile, maintenance complaints, amenity reservations, visitor approvals, and AI group grocery savings.',
    emailPlaceholder: 'resident1@nestly.local',
    allowSignup: true,
    provisionNote:
      'Residents can create a new account or sign in with their registered email. FastAPI isolates your apartment records automatically.',
    highlights: [
      'Household Dashboard, Family Members & Community Notices',
      'Maintenance Tickets with AI Triage & Facility Slot Booking',
      'One-Tap Visitor Approvals, Deliveries & AI Group Buys',
    ],
    bentoCards: [
      {
        label: 'Maintenance & AI',
        metric: '5-Stage Track',
        detail: 'Submit photos, run AI Classify, confirm final repair.',
      },
      {
        label: 'Amenity Slots',
        metric: 'Live BKG Pass',
        detail: 'Real-time double-booking prevention across shared spaces.',
      },
      {
        label: 'Gate Control',
        metric: 'Approve / Deny',
        detail: 'Only residents can authorize incoming visitor passes.',
      },
      {
        label: 'AI Grocery',
        metric: 'Group Savings',
        detail: 'Join community bulk campaigns with deterministic pricing.',
      },
    ],
    badgeClass: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    stageGradientClass: 'from-slate-950 via-emerald-950 to-teal-950',
    glowPrimaryClass: 'bg-emerald-500/25',
    glowSecondaryClass: 'bg-teal-400/20',
    accentTextClass: 'text-emerald-600',
    accentLightTextClass: 'text-emerald-300',
    accentBorderClass: 'border-emerald-400/30',
    buttonClass:
      'bg-emerald-600 hover:bg-emerald-700 focus-visible:outline-emerald-600 text-white shadow-sm shadow-emerald-600/20',
    ringClass: 'focus:border-emerald-600 focus:ring-2 focus:ring-emerald-600/15',
    pillActiveClass: 'bg-emerald-600 text-white shadow-sm',
  },
  security: {
    role: 'security',
    slug: 'security',
    slideNumber: '02',
    path: '/login/security',
    shortLabel: 'Security',
    portalTitle: 'Security Gate Portal',
    loginHeading: 'Security Officer Sign In',
    heroEyebrow: 'GATE OPERATIONS & SAFETY',
    heroHeadline: 'Real-time perimeter & visitor command.',
    tagline:
      'Register incoming visitors, verify live resident approvals, check guests in and out, log deliveries, and run AI anomaly scans.',
    emailPlaceholder: 'security@nestly.local',
    allowSignup: false,
    provisionNote:
      'Security Officer credentials are provisioned by community administration. Self-registration is disabled for perimeter safety.',
    highlights: [
      'Security Command Dashboard & Live Inside Counters',
      'NST Visitor Pass Creation with Duplicate Check-In Lock',
      'Parcel Delivery Alerts, Incident Reports & CSV Exports',
    ],
    bentoCards: [
      {
        label: 'Visitor Gate',
        metric: 'NST-XXXXXX',
        detail: 'Instant reference codes routed straight to host apartments.',
      },
      {
        label: 'Approval Lock',
        metric: 'Zero Bypass',
        detail: 'Entry blocked until resident explicitly clicks Approve.',
      },
      {
        label: 'Anomaly Scan',
        metric: 'Security Agent',
        detail: 'Detect overdue check-ins & repeated rejected entries.',
      },
      {
        label: 'Daily Audit',
        metric: 'CSV Export',
        detail: 'Filter by date, category & status for shift handovers.',
      },
    ],
    badgeClass: 'bg-amber-50 text-amber-800 border-amber-200',
    stageGradientClass: 'from-slate-950 via-stone-950 to-amber-950',
    glowPrimaryClass: 'bg-amber-500/25',
    glowSecondaryClass: 'bg-orange-400/20',
    accentTextClass: 'text-amber-600',
    accentLightTextClass: 'text-amber-300',
    accentBorderClass: 'border-amber-400/30',
    buttonClass:
      'bg-amber-600 hover:bg-amber-700 focus-visible:outline-amber-600 text-white shadow-sm shadow-amber-600/20',
    ringClass: 'focus:border-amber-600 focus:ring-2 focus:ring-amber-600/15',
    pillActiveClass: 'bg-amber-600 text-white shadow-sm',
  },
  admin: {
    role: 'admin',
    slug: 'admin',
    slideNumber: '03',
    path: '/login/admin',
    shortLabel: 'Admin',
    portalTitle: 'Admin Portal',
    loginHeading: 'Administrator Sign In',
    heroEyebrow: 'GOVERNANCE & AI ORCHESTRATION',
    heroHeadline: 'Orchestrate agents, workflows & approvals.',
    tagline:
      'Command the 6-agent AI Control Center, monitor automated workflows, approve bulk supplier orders, and dispatch technicians.',
    emailPlaceholder: 'admin@nestly.local',
    allowSignup: false,
    provisionNote:
      'Administrator access requires a server-verified admin role in Supabase & FastAPI.',
    highlights: [
      'AI Agent Control Center, Workflow Traces & Retries',
      'Financial Approval Checkpoints for Bulk Grocery Orders',
      'Facility Rules, Technician Dispatch & Redacted Audit Logs',
    ],
    bentoCards: [
      {
        label: 'AI Control',
        metric: '6 Agents Live',
        detail: 'Enable or pause specialist agents with instant RBAC guard.',
      },
      {
        label: 'Workflow Engine',
        metric: 'Step Traces',
        detail: 'Inspect tool payloads, retry failures & cancel queued runs.',
      },
      {
        label: 'Human-in-Loop',
        metric: 'Approval Gate',
        detail: 'Authorize bulk supplier purchases before fulfillment.',
      },
      {
        label: 'Security & Audit',
        metric: 'Secret Scrub',
        detail: 'Keys & tokens automatically redacted in frontend logs.',
      },
    ],
    badgeClass: 'bg-indigo-50 text-indigo-700 border-indigo-200',
    stageGradientClass: 'from-slate-950 via-indigo-950 to-violet-950',
    glowPrimaryClass: 'bg-indigo-500/30',
    glowSecondaryClass: 'bg-violet-400/20',
    accentTextClass: 'text-indigo-600',
    accentLightTextClass: 'text-indigo-300',
    accentBorderClass: 'border-indigo-400/30',
    buttonClass:
      'bg-indigo-600 hover:bg-indigo-700 focus-visible:outline-indigo-600 text-white shadow-sm shadow-indigo-600/20',
    ringClass: 'focus:border-indigo-600 focus:ring-2 focus:ring-indigo-600/15',
    pillActiveClass: 'bg-indigo-600 text-white shadow-sm',
  },
  maintenance: {
    role: 'maintenance',
    slug: 'maintenance',
    slideNumber: '04',
    path: '/login/maintenance',
    shortLabel: 'Maintenance',
    portalTitle: 'Maintenance Portal',
    loginHeading: 'Maintenance Staff Sign In',
    heroEyebrow: 'FIELD SERVICE & REPAIRS',
    heroHeadline: 'Clear work orders from dispatch to fix.',
    tagline:
      'Inspect assigned apartment maintenance tickets, start field repairs, and mark work resolved so residents can confirm closure.',
    emailPlaceholder: 'tech1@nestly.local',
    allowSignup: false,
    provisionNote:
      'Maintenance staff are invited by an Admin and activated after email verification, profile completion, and Admin approval.',
    highlights: [
      'Assigned Work Orders Sorted by Priority & Unit',
      'One-Click Transitions: Assigned -> In Progress -> Resolved',
      'Direct Resident Notification & Closure Confirmation Loop',
    ],
    bentoCards: [
      {
        label: 'Active Queue',
        metric: 'Unit Scoped',
        detail: 'See block, floor, apartment & complaint notes at a glance.',
      },
      {
        label: 'Priority SLA',
        metric: 'Urgent -> Low',
        detail: 'Severity levels classified by Maintenance rules & AI.',
      },
      {
        label: 'Field Updates',
        metric: 'Live Status',
        detail: 'Update progress directly from mobile or tablet on site.',
      },
      {
        label: 'Verified Close',
        metric: 'Resident Loop',
        detail: 'Triggers instant resident alert to confirm completion.',
      },
    ],
    badgeClass: 'bg-sky-50 text-sky-700 border-sky-200',
    stageGradientClass: 'from-slate-950 via-sky-950 to-cyan-950',
    glowPrimaryClass: 'bg-sky-500/25',
    glowSecondaryClass: 'bg-cyan-400/20',
    accentTextClass: 'text-sky-600',
    accentLightTextClass: 'text-sky-300',
    accentBorderClass: 'border-sky-400/30',
    buttonClass:
      'bg-sky-600 hover:bg-sky-700 focus-visible:outline-sky-600 text-white shadow-sm shadow-sky-600/20',
    ringClass: 'focus:border-sky-600 focus:ring-2 focus:ring-sky-600/15',
    pillActiveClass: 'bg-sky-600 text-white shadow-sm',
  },
}

const PATH_TO_ROLE: Record<string, UserRole> = {
  '/resident': 'resident',
  '/login/resident': 'resident',
  '/resident/login': 'resident',
  '/security': 'security',
  '/login/security': 'security',
  '/security/login': 'security',
  '/admin': 'admin',
  '/login/admin': 'admin',
  '/admin/login': 'admin',
  '/maintenance': 'maintenance',
  '/login/maintenance': 'maintenance',
  '/maintenance/login': 'maintenance',
  '/technician': 'maintenance',
  '/login/technician': 'maintenance',
  '/technician/login': 'maintenance',
}

export function parseEntityFromPath(pathname: string): UserRole | null {
  const normalized = pathname.trim().toLowerCase().replace(/\/+$/, '') || '/'
  return PATH_TO_ROLE[normalized] ?? null
}

export function parseAuthModeFromSearch(search: string): 'signin' | 'signup' {
  const params = new URLSearchParams(search)
  return params.get('mode') === 'signup' ? 'signup' : 'signin'
}
