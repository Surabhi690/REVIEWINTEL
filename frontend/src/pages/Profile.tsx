import { Camera } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Avatar, Empty, ErrorNote, Loading, ProductCard, Stat } from '../components/ui'
import { api, token, useData } from '../lib/api'
import { useAuth } from '../lib/auth'
import { day, dayTime } from '../lib/format'
import type { ProductCard as Card, User } from '../lib/types'

interface Data {
  user: User; moderated: number
  reviews: { total: number; approved: number; pending: number; rejected: number; flagged: number }
  saved: Card[]; recent: Card[]; activity: { text: string; at: string }[]
}

const Shelf = ({ items, empty }: { items: Card[]; empty: string }) =>
  items.length ? <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">{items.map((p) => <ProductCard key={p.id} product={p} />)}</div> : <Empty>{empty}</Empty>

/** Runs an action and reports how it went next to the form that started it. */
function useAction() {
  const [error, setError] = useState('')
  const [done, setDone] = useState('')
  const run = async (fn: () => Promise<unknown>, message: string) => {
    setError(''); setDone('')
    try { await fn(); setDone(message); return true } catch (e) { setError((e as Error).message); return false }
  }
  const note = <>{done && <p role="status" className="text-sm font-medium text-pos">{done}</p>}<ErrorNote message={error} /></>
  return { run, note, setError }
}

function Settings({ user, onChange }: { user: User; onChange: () => void }) {
  const { user: me, refresh } = useAuth()
  const categories = useData<{ categories: string[] }>('/meta').data?.categories ?? []
  const [name, setName] = useState(user.name)
  const photo = useAction()
  const details = useAction()
  const prefs = useAction()
  const password = useAction()
  const changed = async () => { await refresh(); onChange() }
  const followed = me?.categories ?? []

  const changePassword = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const form = e.currentTarget
    const values = Object.fromEntries(new FormData(form)) as Record<string, string>
    if (values.new_password !== values.confirm) return password.setError('The two new passwords do not match.')
    const ok = await password.run(async () => {
      const res = await api.send<{ token: string }>('/profile/password', { current_password: values.current_password, new_password: values.new_password }, 'PUT')
      token.set(res.token)
    }, 'Password changed. Other signed-in devices have been signed out.')
    if (ok) form.reset()
  }

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <section className="panel space-y-3">
        <h2>Edit profile</h2>
        <div className="flex items-center gap-4">
          <Avatar person={user} size={72} />
          <div className="space-y-1">
            <label className="btn-plain"><Camera size={16} />{user.avatar_url ? 'Change picture' : 'Upload picture'}
              <input type="file" className="sr-only" accept="image/png,image/jpeg,image/webp" onChange={(e) => {
                const file = e.target.files?.[0]
                if (file) photo.run(async () => { await api.upload('/profile/avatar', file); await changed() }, 'Picture updated.')
                e.target.value = ''
              }} /></label>
            {user.avatar_url && <button className="link block text-sm" onClick={() => photo.run(async () => { await api.send('/profile/avatar', undefined, 'DELETE'); await changed() }, 'Picture removed.')}>Remove picture</button>}
            <p className="text-xs text-muted">JPG, PNG or WebP, up to 2 MB.</p>
          </div>
        </div>
        {photo.note}
        <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); details.run(async () => { await api.send('/profile', { name }, 'PUT'); await changed() }, 'Profile saved.') }}>
          <label className="block"><span className="label">Full name</span><input className="field" required minLength={2} maxLength={120} value={name} onChange={(e) => setName(e.target.value)} /></label>
          <label className="block"><span className="label">Email</span><input className="field !bg-wash" readOnly value={user.email} /></label>
          <p className="text-xs text-muted">Email cannot be changed here, because changing it safely needs a verification email.</p>
          <button className="btn">Save profile</button>
          {details.note}
        </form>
      </section>

      <section className="panel space-y-3">
        <h2>Change password</h2>
        <form className="space-y-3" onSubmit={changePassword}>
          {([['current_password', 'Current password', 'current-password'], ['new_password', 'New password', 'new-password'], ['confirm', 'Repeat new password', 'new-password']] as const).map(([field, label, hint]) => (
            <label key={field} className="block"><span className="label">{label}</span><input name={field} type="password" className="field" required minLength={field === 'current_password' ? 1 : 8} maxLength={72} autoComplete={hint} /></label>
          ))}
          <button className="btn">Change password</button>
          {password.note}
        </form>
      </section>

      {user.role === 'customer' && (
        <section className="panel space-y-3 lg:col-span-2">
          <h2>Categories you follow</h2>
          <p className="text-sm text-muted">Products from these show first on your home page.</p>
          <div className="flex flex-wrap gap-2">
            {categories.map((c) => (
              <button key={c} aria-pressed={followed.includes(c)} className={followed.includes(c) ? 'btn' : 'btn-plain'}
                onClick={() => prefs.run(async () => { await api.send('/auth/preferences', { categories: followed.includes(c) ? followed.filter((x) => x !== c) : [...followed, c] }, 'PUT'); await refresh() }, 'Preferences saved.')}>{c}</button>
            ))}
          </div>
          {prefs.note}
        </section>
      )}
    </div>
  )
}

export default function Profile() {
  const { user: me } = useAuth()
  const [params, setParams] = useSearchParams()
  // Saved ids are part of the key so the lists refresh when a heart is clicked.
  const { data, error, reload } = useData<Data>(`/profile?v=${me?.saved_ids?.join('.') ?? ''}`)
  if (!data) return <Loading error={error} />
  const { user, reviews } = data
  const admin = user.role === 'admin'
  const tabs = [['overview', 'Overview'], ...(admin ? [] : [['saved', 'Saved products']]), ['settings', 'Account settings'], ['activity', 'Account activity']]
  const tab = tabs.some(([t]) => t === params.get('tab')) ? params.get('tab') : 'overview'

  return (
    <div className="space-y-5">
      <section className="panel flex flex-col items-center gap-5 !p-6 text-center sm:flex-row sm:text-left">
        <Avatar person={user} size={88} />
        <div className="min-w-0">
          <h1 className="break-words">{user.name}</h1>
          <p className="break-all text-muted">{user.email}</p>
          <p className="mt-1 text-sm"><span className="rounded-full bg-wash px-2.5 py-0.5 font-semibold capitalize">{user.role === 'admin' ? 'Administrator' : 'Customer'}</span>
            <span className="ml-3 text-muted">Joined {day(user.created_at)}</span></p>
        </div>
        <button className="btn-plain sm:ml-auto" onClick={() => setParams({ tab: 'settings' })}>Edit profile</button>
      </section>

      <div role="tablist" className="flex gap-1 overflow-x-auto border-b border-line">
        {tabs.map(([id, name]) => (
          <button key={id} role="tab" aria-selected={tab === id} onClick={() => setParams({ tab: id })}
            className={`cursor-pointer whitespace-nowrap border-b-2 px-3 py-2 text-sm font-semibold ${tab === id ? 'border-brand text-brand' : 'border-transparent text-muted'}`}>{name}</button>
        ))}
      </div>

      {tab === 'overview' && (admin ? (
        <div className="grid gap-3 sm:grid-cols-2">
          <Stat label="Moderation actions taken" value={data.moderated} />
          <Stat label="Review queue" value={<Link className="link !text-lg" to="/admin/reviews?status=pending">Open pending reviews</Link>} />
        </div>
      ) : (
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <Stat label="Reviews submitted" value={reviews.total} to="/mine" />
            <Stat label="Approved" value={reviews.approved} />
            <Stat label="Pending" value={reviews.pending} />
            <Stat label="Rejected" value={reviews.rejected} />
          </div>
          {reviews.flagged > 0 && <p className="text-sm">Reviews under inspection: {reviews.flagged}.</p>}
          <section><h2 className="mb-3">Recently viewed</h2><Shelf items={data.recent.slice(0, 4)} empty="Products you open will be listed here." /></section>
          <section><h2 className="mb-3">Saved products</h2><Shelf items={data.saved.slice(0, 4)} empty="Tap the heart on a product to keep it here." /></section>
        </div>
      ))}
      {tab === 'saved' && <Shelf items={data.saved} empty="Tap the heart on a product to keep it here." />}
      {tab === 'settings' && <Settings user={user} onChange={reload} />}
      {tab === 'activity' && (
        <section className="panel">
          {data.activity.length === 0 ? <p className="text-sm text-muted">No activity recorded yet.</p> : (
            <ul>{data.activity.map((a, i) => <li key={i} className="flex justify-between gap-3 border-b border-line py-2 text-sm"><span>{a.text}</span><span className="text-muted">{dayTime(a.at)}</span></li>)}</ul>
          )}
        </section>
      )}
    </div>
  )
}
