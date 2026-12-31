import { useEffect, useState, type ChangeEvent, type FormEvent } from 'react'
import {
  AlertCircle,
  Building2,
  Camera,
  CheckCircle2,
  Mail,
  Phone,
  Plus,
  Trash2,
  User,
  Users,
} from 'lucide-react'
import {
  ApiClientError,
  createFamilyMember,
  deleteFamilyMember,
  updateProfile,
} from '../lib/api'
import { compressImageFileToDataUrl } from '../lib/imageUtils'
import type { CurrentUser, FamilyMember, FamilyRelationship } from '../types/nestly'
import { LinkApartmentCard } from './LinkApartmentCard'

interface ProfilePanelProps {
  accessToken: string
  user: CurrentUser
  familyMembers: FamilyMember[]
  onUpdated: (updated: CurrentUser) => void
  onFamilyChanged: () => void
}

const RELATIONSHIPS: { value: FamilyRelationship; label: string }[] = [
  { value: 'spouse', label: 'Spouse / Partner' },
  { value: 'child', label: 'Child' },
  { value: 'parent', label: 'Parent' },
  { value: 'sibling', label: 'Sibling' },
  { value: 'other', label: 'Other' },
]

export function ProfilePanel({
  accessToken,
  user,
  familyMembers,
  onUpdated,
  onFamilyChanged,
}: ProfilePanelProps) {
  const [displayName, setDisplayName] = useState(user.display_name)
  const [phone, setPhone] = useState(user.phone ?? '')
  const [avatarUrl, setAvatarUrl] = useState(user.avatar_url ?? '')
  const [skillsInput, setSkillsInput] = useState(user.skills.join(', '))

  useEffect(() => {
    setDisplayName(user.display_name)
    setPhone(user.phone ?? '')
    setAvatarUrl(user.avatar_url ?? '')
    setSkillsInput(user.skills.join(', '))
  }, [user.id, user.display_name, user.phone, user.avatar_url, user.skills])
  const [saving, setSaving] = useState(false)
  const [feedback, setFeedback] = useState<{ type: 'ok' | 'err'; msg: string } | null>(null)

  const [memberName, setMemberName] = useState('')
  const [memberRel, setMemberRel] = useState<FamilyRelationship>('spouse')
  const [memberAge, setMemberAge] = useState('')
  const [memberPhone, setMemberPhone] = useState('')
  const [addingMember, setAddingMember] = useState(false)
  const [removingId, setRemovingId] = useState<string | null>(null)
  const [familyMsg, setFamilyMsg] = useState<{ type: 'ok' | 'err'; msg: string } | null>(null)

  async function handlePhotoUpload(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0]
    if (!file) return
    setFeedback(null)
    try {
      const compressed = await compressImageFileToDataUrl(file, 360, 0.78)
      setAvatarUrl(compressed)
      setFeedback({ type: 'ok', msg: 'Photo ready — click Save profile to persist it.' })
    } catch (err) {
      setFeedback({
        type: 'err',
        msg: err instanceof Error ? err.message : 'Unable to process photo.',
      })
    }
  }

  async function handleSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    setFeedback(null)
    if (displayName.trim().length < 2) {
      setFeedback({ type: 'err', msg: 'Display name must be at least 2 characters.' })
      return
    }
    setSaving(true)
    try {
      const skills =
        user.role === 'maintenance'
          ? skillsInput
              .split(',')
              .map((s) => s.trim().toLowerCase())
              .filter(Boolean)
          : undefined
      const updated = await updateProfile(accessToken, {
        display_name: displayName.trim(),
        phone: phone.trim(),
        avatar_url: avatarUrl.trim(),
        skills,
      })
      onUpdated(updated)
      setFeedback({ type: 'ok', msg: 'Profile details saved to your Supabase record.' })
    } catch (err) {
      setFeedback({
        type: 'err',
        msg: err instanceof ApiClientError ? err.message : 'Failed to update profile.',
      })
    } finally {
      setSaving(false)
    }
  }

  async function handleAddMember(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    setFamilyMsg(null)
    if (memberName.trim().length < 2) {
      setFamilyMsg({ type: 'err', msg: 'Enter family member full name (min 2 chars).' })
      return
    }
    const parsedAge = memberAge.trim() ? Number(memberAge) : undefined
    if (parsedAge !== undefined && (!Number.isInteger(parsedAge) || parsedAge < 0 || parsedAge > 120)) {
      setFamilyMsg({ type: 'err', msg: 'Age must be a valid whole number between 0 and 120.' })
      return
    }
    setAddingMember(true)
    try {
      await createFamilyMember(accessToken, {
        full_name: memberName.trim(),
        relationship: memberRel,
        age: parsedAge,
        phone: memberPhone.trim() || undefined,
        apartment_id: user.apartments[0]?.id,
      })
      setMemberName('')
      setMemberAge('')
      setMemberPhone('')
      setFamilyMsg({ type: 'ok', msg: 'Family member added to household.' })
      onFamilyChanged()
    } catch (err) {
      setFamilyMsg({
        type: 'err',
        msg: err instanceof ApiClientError ? err.message : 'Failed to add family member.',
      })
    } finally {
      setAddingMember(false)
    }
  }

  async function handleRemoveMember(id: string) {
    setFamilyMsg(null)
    setRemovingId(id)
    try {
      await deleteFamilyMember(accessToken, id)
      setFamilyMsg({ type: 'ok', msg: 'Family member removed.' })
      onFamilyChanged()
    } catch (err) {
      setFamilyMsg({
        type: 'err',
        msg: err instanceof ApiClientError ? err.message : 'Could not remove family member.',
      })
    } finally {
      setRemovingId(null)
    }
  }

  const initials = user.display_name
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase())
    .join('')

  return (
    <div className="space-y-6">
      <div className="grid gap-6 lg:grid-cols-3">
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm lg:col-span-2">
          <div className="flex flex-wrap items-center gap-4 border-b border-slate-100 pb-5">
            <div className="relative h-16 w-16 shrink-0 overflow-hidden rounded-2xl bg-slate-900 text-white">
              {avatarUrl ? (
                <img
                  src={avatarUrl}
                  alt={user.display_name}
                  className="h-full w-full object-cover"
                />
              ) : (
                <div className="flex h-full w-full items-center justify-center text-lg font-bold">
                  {initials || <User className="h-6 w-6" />}
                </div>
              )}
            </div>
            <div className="min-w-0 flex-1">
              <h1 className="text-lg font-semibold text-slate-900">{user.display_name}</h1>
              <div className="mt-1 flex flex-wrap items-center gap-3 text-xs text-slate-500">
                <span className="inline-flex items-center gap-1">
                  <Mail className="h-3.5 w-3.5" />
                  {user.email ?? 'Authenticated email'}
                </span>
                {user.phone && (
                  <span className="inline-flex items-center gap-1">
                    <Phone className="h-3.5 w-3.5" />
                    {user.phone}
                  </span>
                )}
              </div>
            </div>
            <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100">
              <Camera className="h-3.5 w-3.5" />
              Upload photo
              <input
                type="file"
                accept="image/*"
                onChange={(e) => void handlePhotoUpload(e)}
                className="hidden"
              />
            </label>
          </div>

          {feedback && (
            <div
              className={`mt-4 flex items-start gap-2 rounded-xl border p-3 text-xs ${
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

          <form onSubmit={handleSubmit} className="mt-5 grid gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-slate-700">Full / Display Name</label>
              <input
                type="text"
                required
                minLength={2}
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700">Phone Number</label>
              <input
                type="text"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder="+1-555-0101"
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div className="sm:col-span-2">
              <label className="block text-xs font-medium text-slate-700">
                Profile Photo URL (or use Upload photo above)
              </label>
              <input
                type="text"
                value={avatarUrl}
                onChange={(e) => setAvatarUrl(e.target.value)}
                placeholder="https://example.com/photo.jpg"
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-xs font-mono"
              />
            </div>

            {user.role === 'maintenance' && (
              <div className="sm:col-span-2">
                <label className="block text-xs font-medium text-slate-700">
                  Maintenance Skills (comma-separated)
                </label>
                <input
                  type="text"
                  value={skillsInput}
                  onChange={(e) => setSkillsInput(e.target.value)}
                  placeholder="plumbing, electrical, hvac"
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            )}

            <div className="flex items-center justify-between sm:col-span-2">
              <span className="text-[11px] text-slate-500">
                Role (<strong className="capitalize">{user.role}</strong> ·{' '}
                <strong className="capitalize">{user.status}</strong>) is server-verified.
              </span>
              <button
                type="submit"
                disabled={saving}
                className="rounded-xl bg-slate-900 px-5 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
              >
                {saving ? 'Saving...' : 'Save profile'}
              </button>
            </div>
          </form>
        </section>

        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
            <Building2 className="h-4 w-4 text-indigo-600" />
            Residence Details
          </h2>
          <p className="mt-0.5 text-xs text-slate-500">
            Verified apartment unit &amp; floor assignment.
          </p>

          {user.apartments.length === 0 ? (
            user.role === 'resident' ? (
              <div className="mt-4">
                <LinkApartmentCard
                  accessToken={accessToken}
                  onLinked={(updated) => {
                    onUpdated(updated)
                    setFeedback({
                      type: 'ok',
                      msg: `Linked apartment ${updated.apartments[0]?.block ?? ''}-${updated.apartments[0]?.unit_number ?? ''} to your profile.`,
                    })
                  }}
                  compact
                />
              </div>
            ) : (
              <div className="mt-4 rounded-xl border border-dashed border-slate-200 bg-slate-50 p-6 text-center text-xs text-slate-500">
                No apartment unit linked to this profile yet.
              </div>
            )
          ) : (
            <div className="mt-4 space-y-3">
              {user.apartments.map((apt) => (
                <div
                  key={apt.id}
                  className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-xs"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-bold text-slate-900">
                      Unit {apt.unit_number}
                    </span>
                    <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-semibold uppercase text-emerald-800">
                      {apt.relationship}
                    </span>
                  </div>
                  <dl className="mt-3 grid grid-cols-3 gap-2 border-t border-slate-200/70 pt-3">
                    <div>
                      <dt className="text-[10px] uppercase text-slate-400">Block</dt>
                      <dd className="font-semibold text-slate-800">Block {apt.block}</dd>
                    </div>
                    <div>
                      <dt className="text-[10px] uppercase text-slate-400">Floor</dt>
                      <dd className="font-semibold text-slate-800">
                        {apt.floor_number ?? 'Ground'}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-[10px] uppercase text-slate-400">Status</dt>
                      <dd className="font-semibold capitalize text-slate-800">{apt.status}</dd>
                    </div>
                  </dl>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>

      {user.role === 'resident' && (
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
                <Users className="h-4 w-4 text-emerald-600" />
                Household &amp; Family Members ({familyMembers.length})
              </h2>
              <p className="mt-0.5 text-xs text-slate-500">
                Keep household occupant records updated for emergency &amp; community access.
              </p>
            </div>
          </div>

          {familyMsg && (
            <div
              className={`mt-4 flex items-start gap-2 rounded-xl border p-3 text-xs ${
                familyMsg.type === 'ok'
                  ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
                  : 'border-rose-200 bg-rose-50 text-rose-700'
              }`}
            >
              {familyMsg.type === 'ok' ? (
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
              ) : (
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              )}
              <span>{familyMsg.msg}</span>
            </div>
          )}

          <div className="mt-4 grid gap-6 lg:grid-cols-2">
            <div>
              {familyMembers.length === 0 ? (
                <div className="rounded-xl border border-dashed border-slate-200 bg-slate-50 p-6 text-center text-xs text-slate-500">
                  No family members registered yet. Add household members using the form.
                </div>
              ) : (
                <ul className="space-y-2.5">
                  {familyMembers.map((m) => (
                    <li
                      key={m.id}
                      className="flex items-center justify-between rounded-xl border border-slate-200 p-3.5"
                    >
                      <div>
                        <p className="text-sm font-semibold text-slate-900">{m.full_name}</p>
                        <p className="text-xs text-slate-500">
                          <span className="capitalize">{m.relationship}</span>
                          {m.age !== null ? ` · Age ${m.age}` : ''}
                          {m.phone ? ` · ${m.phone}` : ''}
                        </p>
                      </div>
                      <button
                        type="button"
                        disabled={removingId === m.id}
                        onClick={() => void handleRemoveMember(m.id)}
                        className="rounded-lg border border-rose-200 bg-rose-50 p-1.5 text-rose-700 hover:bg-rose-100 disabled:opacity-50"
                        title="Remove family member"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <form
              onSubmit={handleAddMember}
              className="space-y-3 rounded-xl border border-slate-200 bg-slate-50/70 p-4"
            >
              <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-600">
                <Plus className="h-3.5 w-3.5" />
                Add Family Member
              </h3>
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="sm:col-span-2">
                  <label className="block text-xs font-medium text-slate-700">Full Name</label>
                  <input
                    type="text"
                    required
                    minLength={2}
                    value={memberName}
                    onChange={(e) => setMemberName(e.target.value)}
                    placeholder="Ananya Mehta"
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700">Relationship</label>
                  <select
                    value={memberRel}
                    onChange={(e) => setMemberRel(e.target.value as FamilyRelationship)}
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                  >
                    {RELATIONSHIPS.map((r) => (
                      <option key={r.value} value={r.value}>
                        {r.label}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700">Age (optional)</label>
                  <input
                    type="number"
                    min={0}
                    max={120}
                    value={memberAge}
                    onChange={(e) => setMemberAge(e.target.value)}
                    placeholder="32"
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
                  />
                </div>
                <div className="sm:col-span-2">
                  <label className="block text-xs font-medium text-slate-700">Phone (optional)</label>
                  <input
                    type="text"
                    value={memberPhone}
                    onChange={(e) => setMemberPhone(e.target.value)}
                    placeholder="+1-555-0142"
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
                  />
                </div>
              </div>
              <button
                type="submit"
                disabled={addingMember}
                className="w-full rounded-xl bg-slate-900 py-2 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
              >
                {addingMember ? 'Adding...' : 'Add family member'}
              </button>
            </form>
          </div>
        </section>
      )}
    </div>
  )
}
