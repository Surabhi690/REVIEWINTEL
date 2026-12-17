import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Analysis } from '../components/ReviewCard'
import ReviewForm from '../components/ReviewForm'
import { Badge, ErrorNote, Loading, Stars, StatusBadge, Thumb } from '../components/ui'
import { api, useData } from '../lib/api'
import { day } from '../lib/format'
import type { Review } from '../lib/types'

function MyReview({ review, reload }: { review: Review; reload: () => void }) {
  const [editing, setEditing] = useState(false)
  const [analysis, setAnalysis] = useState(false)
  const [error, setError] = useState('')
  const product = review.product!
  const remove = async () => {
    if (!window.confirm(`Delete your review of ${product.name}? This cannot be undone.`)) return
    try { await api.send(`/reviews/${review.id}`, undefined, 'DELETE'); reload() } catch (e) { setError((e as Error).message) }
  }
  return (
    <article className="panel" data-review={review.id}>
      <div className="flex gap-4">
        <Link to={`/product/${product.id}`}><Thumb product={product} size={72} /></Link>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <h3><Link className="hover:text-brand" to={`/product/${product.id}`}>{product.name}</Link></h3>
            <StatusBadge status={review.status} />
          </div>
          <div className="mt-1 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
            <Stars value={review.rating} />
            {review.sentiment && <span className="flex items-center gap-1 text-muted">AI sentiment: <Badge label={review.sentiment.label} /></span>}
            <span className="text-muted">Submitted {day(review.received_at)}</span>
          </div>
        </div>
      </div>
      <p className="mt-3 max-w-[70ch]">{review.body}</p>
      {review.pros && <p className="mt-1 text-sm"><b>Liked:</b> {review.pros}</p>}
      {review.cons && <p className="mt-1 text-sm"><b>Disliked:</b> {review.cons}</p>}
      {review.images.length > 0 && <div className="mt-2 flex gap-2">{review.images.map((src) => <a key={src} href={src} target="_blank" rel="noreferrer"><img src={src} alt="Your photo" className="h-20 w-20 rounded object-cover" /></a>)}</div>}
      {review.moderator_note && <p className="mt-2 rounded-md bg-neg/5 px-3 py-2 text-sm"><b>Moderator's reason:</b> {review.moderator_note}</p>}
      <div className="mt-3 flex flex-wrap gap-2">
        <button className="btn-plain" onClick={() => setEditing(!editing)}>{editing ? 'Close editor' : 'Edit'}</button>
        <button className="btn-plain" onClick={() => setAnalysis(!analysis)}>{analysis ? 'Hide analysis' : 'Show analysis'}</button>
        <button className="btn-plain !text-neg" onClick={remove}>Delete</button>
      </div>
      <ErrorNote message={error} />
      {analysis && <Analysis review={review} />}
      {editing && (
        <div className="mt-4 border-t border-line pt-4">
          <p className="mb-3 text-sm text-muted">Saving a change sends the review back for approval.</p>
          <ReviewForm key={review.id} productId={product.id} initial={review} onSaved={reload} />
        </div>
      )}
    </article>
  )
}

const FILTERS = [['', 'Total submitted'], ['approved', 'Approved'], ['pending', 'Pending'], ['rejected', 'Rejected'], ['flagged', 'Under inspection']]

export default function MyReviews() {
  const { data, error, reload } = useData<Review[]>('/me/reviews')
  const [status, setStatus] = useState('')
  if (!data) return <Loading error={error} />
  const count = (s: string) => data.filter((r) => !s || r.status === s).length
  const shown = data.filter((r) => !status || r.status === status)
  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <h1>My reviews</h1>
      {data.length === 0 ? (
        <div className="panel space-y-3 py-12 text-center">
          <h2>No reviews yet</h2>
          <p className="text-muted">Pick something you have used and tell the next buyer how it went.</p>
          <Link className="btn" to="/explore">Find a product to review</Link>
        </div>
      ) : (
        <>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {FILTERS.filter(([s]) => s !== 'flagged' || count(s) > 0).map(([s, name]) => (
              <button key={s} onClick={() => setStatus(s)} aria-pressed={status === s} className={`panel cursor-pointer !p-4 text-left ${status === s ? '!border-ink' : ''}`}>
                <span className="block text-sm text-muted">{name}</span>
                <span className="font-display text-3xl font-bold">{count(s)}</span>
              </button>
            ))}
          </div>
          {shown.length === 0 && <p className="text-muted">No reviews with this status.</p>}
          {shown.map((r) => <MyReview key={r.id} review={r} reload={reload} />)}
        </>
      )}
    </div>
  )
}
