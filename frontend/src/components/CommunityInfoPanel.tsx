import { useState, type FormEvent } from 'react'
import {
  AlertCircle,
  CalendarDays,
  CheckCircle2,
  Mail,
  MapPin,
  Megaphone,
  Phone,
  Pin,
  Plus,
  RefreshCw,
  ShieldAlert,
} from 'lucide-react'
import {
  ApiClientError,
  createCommunityContact,
  publishCommunityEvent,
  publishCommunityNotice,
} from '../lib/api'
import type { CommunityInfoResponse, CurrentUser, NoticeCategory } from '../types/nestly'

interface CommunityInfoPanelProps {
  accessToken: string
  user: CurrentUser
  info: CommunityInfoResponse | null
  loading: boolean
  error: string | null
  onRefresh: () => void
}

const NOTICE_BADGE: Record<NoticeCategory, string> = {
  general: 'bg-slate-100 text-slate-700',
  maintenance: 'bg-amber-100 text-amber-800',
  security: 'bg-indigo-100 text-indigo-800',
  billing: 'bg-emerald-100 text-emerald-800',
  urgent: 'bg-rose-100 text-rose-800',
}

export function CommunityInfoPanel({
  accessToken,
  user,
  info,
  loading,
  error,
  onRefresh,
}: CommunityInfoPanelProps) {
  const [noticeFilter, setNoticeFilter] = useState<'all' | NoticeCategory>('all')
  const [showAdminForm, setShowAdminForm] = useState(false)

  // Admin publish state
  const [title, setTitle] = useState('')
  const [content, setContent] = useState('')
  const [category, setCategory] = useState<NoticeCategory>('general')
  const [pinned, setPinned] = useState(false)

  const [eventTitle, setEventTitle] = useState('')
  const [eventLocation, setEventLocation] = useState('')
  const [eventDate, setEventDate] = useState('')
  const [eventDesc, setEventDesc] = useState('')

  const [contactName, setContactName] = useState('')
  const [contactRole, setContactRole] = useState('')
  const [contactDept, setContactDept] = useState('')
  const [contactPhone, setContactPhone] = useState('')
  const [contactEmergency, setContactEmergency] = useState(false)

  const [busy, setBusy] = useState(false)
  const [feedback, setFeedback] = useState<{ type: 'ok' | 'err'; msg: string } | null>(null)

  const filteredNotices = (info?.notices ?? []).filter(
    (n) => noticeFilter === 'all' || n.category === noticeFilter,
  )

  async function handlePublishNotice(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    setFeedback(null)
    setBusy(true)
    try {
      await publishCommunityNotice(accessToken, {
        title: title.trim(),
        content: content.trim(),
        category,
        pinned,
      })
      setTitle('')
      setContent('')
      setPinned(false)
      setFeedback({ type: 'ok', msg: 'Announcement published.' })
      onRefresh()
    } catch (err) {
      setFeedback({
        type: 'err',
        msg: err instanceof ApiClientError ? err.message : 'Failed to publish notice.',
      })
    } finally {
      setBusy(false)
    }
  }

  async function handlePublishEvent(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    setFeedback(null)
    setBusy(true)
    try {
      await publishCommunityEvent(accessToken, {
        title: eventTitle.trim(),
        description: eventDesc.trim(),
        location: eventLocation.trim(),
        event_date: new Date(eventDate).toISOString(),
        organizer: user.display_name,
      })
      setEventTitle('')
      setEventLocation('')
      setEventDesc('')
      setEventDate('')
      setFeedback({ type: 'ok', msg: 'Community event added.' })
      onRefresh()
    } catch (err) {
      setFeedback({
        type: 'err',
        msg: err instanceof ApiClientError ? err.message : 'Failed to add event.',
      })
    } finally {
      setBusy(false)
    }
  }

  async function handleAddContact(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    setFeedback(null)
    setBusy(true)
    try {
      await createCommunityContact(accessToken, {
        name: contactName.trim(),
        role_title: contactRole.trim(),
        department: contactDept.trim(),
        phone: contactPhone.trim(),
        availability: contactEmergency ? '24/7 Emergency' : 'Daily · 09:00–18:00',
        is_emergency: contactEmergency,
      })
      setContactName('')
      setContactRole('')
      setContactDept('')
      setContactPhone('')
      setContactEmergency(false)
      setFeedback({ type: 'ok', msg: 'Directory contact added.' })
      onRefresh()
    } catch (err) {
      setFeedback({
        type: 'err',
        msg: err instanceof ApiClientError ? err.message : 'Failed to add contact.',
      })
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Community Information Hub</h1>
          <p className="text-xs text-slate-500">
            Live notices, upcoming neighborhood events, and verified emergency &amp; office contacts.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {user.role === 'admin' && (
            <button
              type="button"
              onClick={() => setShowAdminForm((prev) => !prev)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-3.5 py-2 text-xs font-medium text-white hover:bg-slate-800"
            >
              <Plus className="h-3.5 w-3.5" />
              {showAdminForm ? 'Hide Publisher' : 'Publish Update'}
            </button>
          )}
          <button
            type="button"
            onClick={onRefresh}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700">
          {error}
        </div>
      )}

      {feedback && (
        <div
          className={`flex items-start gap-2 rounded-xl border p-3 text-xs ${
            feedback.type === 'ok'
              ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
              : 'border-rose-200 bg-rose-50 text-rose-700'
          }`}
        >
          {feedback.type === 'ok' ? (
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
          ) : (
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          )}
          <span>{feedback.msg}</span>
        </div>
      )}

      {user.role === 'admin' && showAdminForm && (
        <div className="grid gap-4 rounded-2xl border border-indigo-200 bg-indigo-50/40 p-5 lg:grid-cols-3">
          <form onSubmit={handlePublishNotice} className="space-y-2.5 rounded-xl bg-white p-4 shadow-xs">
            <h3 className="text-xs font-semibold text-slate-900">Post Announcement</h3>
            <input
              type="text"
              required
              minLength={3}
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Notice title"
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
            />
            <textarea
              required
              minLength={5}
              rows={2}
              value={content}
              onChange={(e) => setContent(e.target.value)}
              placeholder="Announcement details..."
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
            />
            <div className="flex items-center justify-between gap-2">
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value as NoticeCategory)}
                className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs"
              >
                <option value="general">General</option>
                <option value="maintenance">Maintenance</option>
                <option value="security">Security</option>
                <option value="billing">Billing</option>
                <option value="urgent">Urgent</option>
              </select>
              <label className="flex items-center gap-1.5 text-xs text-slate-600">
                <input
                  type="checkbox"
                  checked={pinned}
                  onChange={(e) => setPinned(e.target.checked)}
                />
                Pin notice
              </label>
            </div>
            <button
              type="submit"
              disabled={busy}
              className="w-full rounded-lg bg-slate-900 py-1.5 text-xs font-medium text-white"
            >
              Publish Notice
            </button>
          </form>

          <form onSubmit={handlePublishEvent} className="space-y-2.5 rounded-xl bg-white p-4 shadow-xs">
            <h3 className="text-xs font-semibold text-slate-900">Add Upcoming Event</h3>
            <input
              type="text"
              required
              minLength={3}
              value={eventTitle}
              onChange={(e) => setEventTitle(e.target.value)}
              placeholder="Event title"
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
            />
            <input
              type="text"
              required
              value={eventLocation}
              onChange={(e) => setEventLocation(e.target.value)}
              placeholder="Location (e.g. Clubhouse Hall)"
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
            />
            <input
              type="datetime-local"
              required
              value={eventDate}
              onChange={(e) => setEventDate(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
            />
            <input
              type="text"
              value={eventDesc}
              onChange={(e) => setEventDesc(e.target.value)}
              placeholder="Short description"
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
            />
            <button
              type="submit"
              disabled={busy}
              className="w-full rounded-lg bg-slate-900 py-1.5 text-xs font-medium text-white"
            >
              Add Event
            </button>
          </form>

          <form onSubmit={handleAddContact} className="space-y-2.5 rounded-xl bg-white p-4 shadow-xs">
            <h3 className="text-xs font-semibold text-slate-900">Add Directory Contact</h3>
            <input
              type="text"
              required
              value={contactName}
              onChange={(e) => setContactName(e.target.value)}
              placeholder="Name / Desk"
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
            />
            <div className="grid grid-cols-2 gap-2">
              <input
                type="text"
                required
                value={contactRole}
                onChange={(e) => setContactRole(e.target.value)}
                placeholder="Role"
                className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
              />
              <input
                type="text"
                required
                value={contactDept}
                onChange={(e) => setContactDept(e.target.value)}
                placeholder="Department"
                className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
              />
            </div>
            <input
              type="text"
              required
              value={contactPhone}
              onChange={(e) => setContactPhone(e.target.value)}
              placeholder="Phone number"
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
            />
            <label className="flex items-center gap-1.5 text-xs text-slate-600">
              <input
                type="checkbox"
                checked={contactEmergency}
                onChange={(e) => setContactEmergency(e.target.checked)}
              />
              Mark as 24/7 emergency contact
            </label>
            <button
              type="submit"
              disabled={busy}
              className="w-full rounded-lg bg-slate-900 py-1.5 text-xs font-medium text-white"
            >
              Add Contact
            </button>
          </form>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm lg:col-span-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <Megaphone className="h-4 w-4 text-indigo-600" />
              Notices &amp; Announcements
            </h2>
            <div className="flex flex-wrap gap-1">
              {(['all', 'general', 'maintenance', 'security', 'urgent'] as const).map((cat) => (
                <button
                  key={cat}
                  type="button"
                  onClick={() => setNoticeFilter(cat)}
                  className={`rounded-full px-2.5 py-0.5 text-[11px] font-medium capitalize transition ${
                    noticeFilter === cat
                      ? 'bg-slate-900 text-white'
                      : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                  }`}
                >
                  {cat}
                </button>
              ))}
            </div>
          </div>

          {loading && !info ? (
            <div className="mt-4 space-y-3">
              <div className="h-20 animate-pulse rounded-xl bg-slate-100" />
              <div className="h-20 animate-pulse rounded-xl bg-slate-100" />
            </div>
          ) : filteredNotices.length === 0 ? (
            <div className="mt-5 rounded-xl border border-dashed border-slate-200 bg-slate-50 p-8 text-center text-xs text-slate-500">
              No announcements match this filter yet.
            </div>
          ) : (
            <ul className="mt-4 space-y-3">
              {filteredNotices.map((n) => (
                <li
                  key={n.id}
                  className={`rounded-xl border p-4 ${
                    n.pinned ? 'border-amber-200 bg-amber-50/30' : 'border-slate-200 bg-white'
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="flex items-center gap-1.5 text-sm font-semibold text-slate-900">
                      {n.pinned && <Pin className="h-3.5 w-3.5 text-amber-600" />}
                      {n.title}
                    </h3>
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-[10px] font-semibold uppercase ${NOTICE_BADGE[n.category]}`}
                    >
                      {n.category}
                    </span>
                  </div>
                  <p className="mt-2 text-xs leading-relaxed text-slate-600">{n.content}</p>
                  <p className="mt-2 text-[11px] text-slate-400">
                    Posted {new Date(n.created_at).toLocaleString()}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
            <CalendarDays className="h-4 w-4 text-emerald-600" />
            Upcoming Events
          </h2>
          {!info || info.events.length === 0 ? (
            <div className="mt-5 rounded-xl border border-dashed border-slate-200 bg-slate-50 p-6 text-center text-xs text-slate-500">
              No upcoming community events scheduled.
            </div>
          ) : (
            <ul className="mt-4 space-y-3">
              {info.events.map((ev) => {
                const dt = new Date(ev.event_date)
                return (
                  <li key={ev.id} className="rounded-xl border border-slate-200 p-3.5">
                    <div className="flex items-start gap-3">
                      <div className="flex h-11 w-11 shrink-0 flex-col items-center justify-center rounded-xl bg-emerald-50 text-emerald-700">
                        <span className="text-[10px] font-bold uppercase">
                          {dt.toLocaleString(undefined, { month: 'short' })}
                        </span>
                        <span className="text-sm font-bold leading-none">{dt.getDate()}</span>
                      </div>
                      <div className="min-w-0 flex-1">
                        <p className="text-sm font-semibold text-slate-900">{ev.title}</p>
                        {ev.description && (
                          <p className="mt-0.5 text-xs text-slate-600">{ev.description}</p>
                        )}
                        <p className="mt-1.5 flex items-center gap-1 text-[11px] text-slate-500">
                          <MapPin className="h-3 w-3 shrink-0" />
                          {ev.location} · {dt.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                        </p>
                      </div>
                    </div>
                  </li>
                )
              })}
            </ul>
          )}
        </section>
      </div>

      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
          <Phone className="h-4 w-4 text-slate-700" />
          Important Community Contacts
        </h2>
        <p className="mt-0.5 text-xs text-slate-500">
          Direct phone &amp; desk numbers for security, management, and maintenance teams.
        </p>

        {!info || info.contacts.length === 0 ? (
          <div className="mt-4 rounded-xl border border-dashed border-slate-200 bg-slate-50 p-6 text-center text-xs text-slate-500">
            No community contacts configured yet. Run <code className="rounded bg-slate-100 px-1">seed_community.py</code>.
          </div>
        ) : (
          <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {info.contacts.map((c) => (
              <div
                key={c.id}
                className={`rounded-xl border p-4 ${
                  c.is_emergency
                    ? 'border-rose-200 bg-rose-50/40'
                    : 'border-slate-200 bg-slate-50/50'
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="text-sm font-semibold text-slate-900">{c.name}</p>
                    <p className="text-xs text-slate-600">{c.role_title}</p>
                  </div>
                  {c.is_emergency && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-rose-100 px-2 py-0.5 text-[10px] font-semibold uppercase text-rose-700">
                      <ShieldAlert className="h-3 w-3" />
                      Emergency
                    </span>
                  )}
                </div>
                <div className="mt-3 space-y-1 text-xs text-slate-700">
                  <p className="flex items-center gap-1.5 font-medium">
                    <Phone className="h-3.5 w-3.5 text-slate-400" />
                    <a href={`tel:${c.phone}`} className="hover:underline">
                      {c.phone}
                    </a>
                  </p>
                  {c.email && (
                    <p className="flex items-center gap-1.5 text-slate-600">
                      <Mail className="h-3.5 w-3.5 text-slate-400" />
                      <a href={`mailto:${c.email}`} className="hover:underline">
                        {c.email}
                      </a>
                    </p>
                  )}
                  <p className="text-[11px] text-slate-500">
                    {c.department} · {c.availability}
                  </p>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}
