import { Flag, ThumbsUp } from 'lucide-react'
import { useState } from 'react'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { ago } from '../lib/format'
import type { Review } from '../lib/types'
import { Badge, COLOR, SampleTag, Stars } from './ui'

const VERIFICATION: Record<string, string> = {
  verified: 'Verified purchase', claimed: 'Says they bought it (not verified)', unverified: 'Purchase not verified',
}

export function Analysis({ review }: { review: Review }) {
  const a = review.analysis
  if (!a || !review.sentiment) return null
  const { confidence, model } = review.sentiment
  return (
    <dl className="mt-3 grid gap-x-6 gap-y-2 rounded-md bg-wash p-4 text-sm sm:grid-cols-[10rem_1fr]">
      <dt className="text-muted">Sentiment</dt>
      <dd><Badge label={review.sentiment.label} /> <span className="text-muted">
        {confidence != null ? `model score ${Math.round(confidence * 100)}%` : 'this engine gives no confidence score'} ({model})</span></dd>
      <dt className="text-muted">Praise</dt><dd>{a.statements.positive.join('; ') || 'None found'}</dd>
      <dt className="text-muted">Complaints</dt><dd>{a.statements.negative.join('; ') || 'None found'}</dd>
      <dt className="text-muted">Key phrases</dt><dd>{a.key_phrases.join(', ') || 'None found'}</dd>
      {a.mentions.length > 0 && <><dt className="text-muted">Product details named</dt><dd>{a.mentions.join(', ')}</dd></>}
      <dt className="text-muted">Detail</dt><dd>{a.quality.detail}, {a.quality.word_count} words, {a.quality.aspects_covered} aspects</dd>
      <dt className="text-muted">Checks</dt><dd>{a.flags.join('. ') || 'Nothing unusual'}</dd>
    </dl>
  )
}

export default function ReviewCard({ review, onEdit, showProduct }: { review: Review; onEdit?: (r: Review) => void; showProduct?: boolean }) {
  const { user } = useAuth()
  const [helpful, setHelpful] = useState(review.helpful)
  const [note, setNote] = useState('')
  const [reporting, setReporting] = useState(false)
  const [reason, setReason] = useState('')
  const [open, setOpen] = useState(false)

  const act = async (fn: () => Promise<void>) => {
    if (!user) return setNote('Sign in to do that.')
    try { await fn() } catch (e) { setNote((e as Error).message) }
  }

  return (
    <article className="border-b border-line py-4">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
        <Stars value={review.rating} />
        {review.sentiment && <Badge label={review.sentiment.label} />}
        <span className="text-muted" title={review.date ?? ''}>{ago(review.date)}</span>
        {review.is_synthetic && <SampleTag />}
        {review.status !== 'approved' && <span className="rounded bg-wash px-1.5 text-xs font-medium">{review.status === 'pending' ? 'Waiting for approval' : review.status}</span>}
      </div>
      {showProduct && <p className="mt-1 font-semibold">{review.product_name}</p>}
      <p className="mt-2 max-w-[70ch]">{review.body}</p>
      {review.pros && <p className="mt-1 text-sm"><b>Liked:</b> {review.pros}</p>}
      {review.cons && <p className="mt-1 text-sm"><b>Disliked:</b> {review.cons}</p>}
      {review.images.length > 0 && <div className="mt-2 flex gap-2">{review.images.map((src) => <a key={src} href={src} target="_blank" rel="noreferrer"><img src={src} alt="Photo from reviewer" className="h-20 w-20 rounded object-cover" /></a>)}</div>}
      {review.aspects.length > 0 && (
        <ul className="mt-2 flex flex-wrap gap-1.5">
          {review.aspects.map((a) => <li key={a.aspect + a.polarity} title={a.snippet} className="rounded-full border px-2 text-xs" style={{ borderColor: COLOR[a.polarity as 'positive'] }}>{a.aspect}: {a.polarity}</li>)}
        </ul>
      )}
      <p className="mt-2 text-sm text-muted">
        {review.author}. {review.source === 'external' ? 'External review from ' : 'Written on '}
        {review.source_url ? <a className="link" href={review.source_url} target="_blank" rel="noreferrer">{review.source_name}</a> : review.source_name}. {VERIFICATION[review.verification]}.
      </p>
      <div className="mt-2 flex flex-wrap gap-4 text-sm text-muted">
        {review.mine ? (
          <>
            {onEdit && <button className="link" onClick={() => onEdit(review)}>Edit review</button>}
            {review.analysis && <button className="link" onClick={() => setOpen(!open)}>{open ? 'Hide analysis' : 'Show analysis'}</button>}
          </>
        ) : (
          <>
            <button className="flex cursor-pointer items-center gap-1 hover:text-ink" onClick={() => act(async () => setHelpful((await api.send<{ helpful: number }>(`/reviews/${review.id}/helpful`)).helpful))}><ThumbsUp size={14} /> Helpful ({helpful})</button>
            <button className="flex cursor-pointer items-center gap-1 hover:text-ink" onClick={() => setReporting(!reporting)}><Flag size={14} /> Report</button>
          </>
        )}
        {note && <span role="status">{note}</span>}
      </div>
      {reporting && (
        <form className="mt-2 flex gap-2" onSubmit={(e) => { e.preventDefault(); act(async () => { setNote((await api.send<{ message: string }>(`/reviews/${review.id}/report`, { reason })).message); setReporting(false) }) }}>
          <input className="field max-w-md" required minLength={5} value={reason} onChange={(e) => setReason(e.target.value)} placeholder="What is wrong with this review?" aria-label="Reason for report" />
          <button className="btn-plain">Send report</button>
        </form>
      )}
      {open && <Analysis review={review} />}
    </article>
  )
}
