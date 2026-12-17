import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { localDate } from '../lib/format'
import type { Review } from '../lib/types'
import { Analysis } from './ReviewCard'
import { ErrorNote, StatusBadge } from './ui'

const SCORES = [['quality_rating', 'Product quality', 'quality'], ['value_rating', 'Value for money', 'value'],
  ['packaging_rating', 'Packaging', 'packaging'], ['performance_rating', 'Performance', 'performance']] as const

// Give this a `key` of the review being edited, so switching reviews starts a fresh form.
export default function ReviewForm({ productId, initial, onSaved }: { productId: number; initial?: Review; onSaved: (review: Review) => void }) {
  const { user } = useAuth()
  const [form, setForm] = useState({
    rating: initial?.rating ?? 0, body: initial?.body ?? '', pros: initial?.pros ?? '', cons: initial?.cons ?? '',
    purchased: initial ? initial.verification !== 'unverified' : false, experienced_on: initial?.date ?? '',
    ...Object.fromEntries(SCORES.map(([key, , short]) => [key, initial?.ratings[short] ?? ''])),
  } as Record<string, string | number | boolean>)
  const [photos, setPhotos] = useState<File[]>([])
  const [saved, setSaved] = useState<Review | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (key: string, value: string | number | boolean) => setForm((f) => ({ ...f, [key]: value }))

  if (!user) return <p className="text-sm"><Link className="link" to="/login">Sign in</Link> to write about your own experience.</p>

  if (saved) return (
    <div role="status">
      <p className="flex flex-wrap items-center gap-2 font-semibold text-pos">
        Your review has been submitted successfully and is awaiting administrator approval. <StatusBadge status="pending" /></p>
      <ErrorNote message={error} />
      <p className="mt-1 text-sm"><Link className="link" to="/mine">See it in My Reviews</Link></p>
      <Analysis review={saved} />
    </div>
  )

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    if (!form.rating) return setError('Choose a star rating.')
    setBusy(true)
    setError('')
    const body = { ...form, experienced_on: form.experienced_on || null, ...Object.fromEntries(SCORES.map(([k]) => [k, form[k] ? Number(form[k]) : null])) }
    try {
      const review = initial
        ? await api.send<Review>(`/reviews/${initial.id}`, body, 'PUT')
        : await api.send<Review>(`/products/${productId}/reviews`, body)
      const failed: string[] = []
      for (const photo of photos) await api.upload(`/reviews/${review.id}/images`, photo).catch((err) => failed.push(`${photo.name}: ${err.message}`))
      if (failed.length) setError(`The review was saved, but a photo was not. ${failed.join(' ')}`)
      setSaved(review)
      onSaved(review)
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
      <fieldset className="sm:col-span-2">
        <legend className="label">Overall rating</legend>
        <div className="flex gap-2">
          {[1, 2, 3, 4, 5].map((n) => (
            <button type="button" key={n} aria-pressed={form.rating === n} onClick={() => set('rating', n)}
              className={`h-9 w-12 cursor-pointer rounded-md border text-sm font-semibold ${form.rating === n ? 'border-ink bg-ink text-white' : 'border-line'}`}>{n}★</button>
          ))}
        </div>
      </fieldset>
      <label className="sm:col-span-2"><span className="label">Your experience</span>
        <textarea className="field" rows={4} required minLength={15} maxLength={5000} value={form.body as string} onChange={(e) => set('body', e.target.value)}
          placeholder="What did you use it for, how long, what went well and what did not?" /></label>
      <label><span className="label">What you liked</span><input className="field" maxLength={600} value={form.pros as string} onChange={(e) => set('pros', e.target.value)} /></label>
      <label><span className="label">What you disliked</span><input className="field" maxLength={600} value={form.cons as string} onChange={(e) => set('cons', e.target.value)} /></label>
      {SCORES.map(([key, label]) => (
        <label key={key}><span className="label">{label}</span>
          <select className="field" value={form[key] as string} onChange={(e) => set(key, e.target.value)}>
            <option value="">Not rated</option>{[1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>{n} of 5</option>)}
          </select></label>
      ))}
      <label><span className="label">Date of experience (optional)</span>
        <input className="field" type="date" max={localDate()} value={form.experienced_on as string} onChange={(e) => set('experienced_on', e.target.value)} /></label>
      <label><span className="label">Photos (up to 3, 3 MB each)</span>
        <input className="field" type="file" accept="image/png,image/jpeg,image/webp" multiple onChange={(e) => setPhotos([...(e.target.files ?? [])].slice(0, 3))} /></label>
      <label className="flex items-center gap-2 text-sm sm:col-span-2">
        <input type="checkbox" checked={form.purchased as boolean} onChange={(e) => set('purchased', e.target.checked)} /> I bought this product myself</label>
      <div className="space-y-2 sm:col-span-2">
        <ErrorNote message={error} />
        <button className="btn" disabled={busy}>{busy ? 'Analysing…' : initial ? 'Save changes' : 'Post review'}</button>
      </div>
    </form>
  )
}
