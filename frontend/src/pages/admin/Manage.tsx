import { useState, type FormEvent } from 'react'
import { useSearchParams } from 'react-router-dom'
import ReviewCard from '../../components/ReviewCard'
import { Empty, ErrorNote, Loading, title } from '../../components/ui'
import { api, useData } from '../../lib/api'
import type { ProductCard, Review } from '../../lib/types'

function Actions({ review, done }: { review: Review; done: () => void }) {
  const [reason, setReason] = useState('')
  const [error, setError] = useState('')
  const [log, setLog] = useState<{ by: string; from: string; to: string; reason: string; at: string }[] | null>(null)
  const run = async (path: string, body?: object) => {
    setError('')
    try { await api.send(`/admin/reviews/${review.id}/${path}`, body); done() } catch (e) { setError((e as Error).message) }
  }
  return (
    <div className="space-y-2 py-2">
      {!!review.flags?.length && <p className="text-sm"><b>Why to look:</b> {review.flags.join('. ')}. This is not proof the review is fake.</p>}
      {!!review.reports?.length && <p className="text-sm text-neg"><b>Reported:</b> {review.reports.join('; ')}</p>}
      <div className="flex flex-wrap gap-2">
        <input className="field !w-72" placeholder="Reason (needed to reject or flag)" aria-label="Moderation reason" value={reason} onChange={(e) => setReason(e.target.value)} />
        {([['approved', 'Approve'], ['rejected', 'Reject'], ['flagged', 'Flag for inspection'], ['pending', 'Set pending']] as const)
          .filter(([s]) => s !== review.status).map(([status, label]) => <button key={status} className="btn-plain" onClick={() => run('moderate', { status, reason })}>{label}</button>)}
        {review.verification === 'claimed' && !review.is_synthetic && <button className="btn-plain" onClick={() => run('verify')}>Mark purchase verified</button>}
        <button className="link text-sm" onClick={async () => setLog(await api.get(`/admin/reviews/${review.id}/history`))}>History</button>
      </div>
      <ErrorNote message={error} />
      {log && <ul className="text-sm text-muted">{log.length === 0 && <li>No moderation actions yet.</li>}{log.map((h) => <li key={h.at}>{h.at.slice(0, 16).replace('T', ' ')} {h.by}: {h.from} to {h.to}. {h.reason}</li>)}</ul>}
    </div>
  )
}

export function Moderation() {
  const [params, setParams] = useSearchParams()
  const [version, setVersion] = useState(0)
  const page = +(params.get('page') ?? 1)
  const { data, error } = useData<{ total: number; items: Review[] }>(`/admin/reviews?${params}&v=${version}`)
  const products = useData<ProductCard[]>('/admin/products').data ?? []
  const set = (key: string, value: string) => {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    if (key !== 'page') next.delete('page')
    setParams(next)
  }
  const select = (key: string, label: string, options: [string, string][]) => (
    <select className="field !w-auto" aria-label={label} value={params.get(key) ?? ''} onChange={(e) => set(key, e.target.value)}>
      <option value="">{label}</option>{options.map(([v, t]) => <option key={v} value={v}>{t}</option>)}
    </select>
  )
  const same = (list: string[]) => list.map((v) => [v, title(v)] as [string, string])
  return (
    <div className="space-y-4">
      <h1>Reviews and moderation</h1>
      <div className="flex flex-wrap gap-2">
        {select('queue', 'All reviews', [['reported', 'Reported'], ['duplicates', 'Potential duplicates'], ['suspicious', 'Suspicious patterns']])}
        {select('status', 'Any status', same(['pending', 'approved', 'rejected', 'flagged']))}
        {select('sentiment', 'Any sentiment', same(['positive', 'negative', 'neutral', 'mixed']))}
        {select('product_id', 'Any product', products.map((p) => [String(p.id), p.name]))}
        <input className="field !w-56" placeholder="Search review text" aria-label="Search review text" value={params.get('q') ?? ''} onChange={(e) => set('q', e.target.value)} />
        <button className="link text-sm" onClick={() => setParams({})}>Clear filters</button>
      </div>
      {params.get('aspect') && <p className="text-sm">Aspect: {params.get('aspect')} {params.get('polarity')}</p>}
      {!data ? <Loading error={error} /> : (
        <>
          <p className="text-sm text-muted">{data.total} reviews match</p>
          {data.items.length === 0 && <Empty>Nothing in this view.</Empty>}
          {data.items.map((r) => (
            <div key={`${r.id}-${version}`} className="panel !py-1">
              <ReviewCard review={{ ...r, mine: false }} showProduct />
              <Actions review={r} done={() => setVersion((v) => v + 1)} />
            </div>
          ))}
          <div className="flex items-center gap-3 text-sm">
            <button className="btn-plain" disabled={page <= 1} onClick={() => set('page', String(page - 1))}>Previous</button>
            Page {page} of {Math.max(1, Math.ceil(data.total / 15))}
            <button className="btn-plain" disabled={page * 15 >= data.total} onClick={() => set('page', String(page + 1))}>Next</button>
          </div>
        </>
      )}
    </div>
  )
}

const REPORTS = [['products', 'Product-wise'], ['sentiment', 'Sentiment'], ['reviews', 'Review dataset'], ['insights', 'AI insights'],
  ['monthly', 'Monthly analytics'], ['negative', 'Negative feedback'], ['positive', 'Positive feedback']]
const LEVELS = [['limited', 'Limited evidence from'], ['emerging', 'Emerging pattern from'], ['established', 'More established from'], ['large', 'Larger sample from']]

export function Reports() {
  const meta = useData<{ thresholds: Record<string, number> }>('/meta')
  const log = useData<{ by: string; action: string; detail: string; at: string }[]>('/admin/audit')
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const guard = async (fn: () => Promise<string | void>) => {
    setError(''); setMessage('')
    try { const m = await fn(); if (m) setMessage(m); log.reload() } catch (e) { setError((e as Error).message) }
  }
  const save = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const body = Object.fromEntries([...new FormData(e.currentTarget)].map(([k, v]) => [k, Number(v)]))
    guard(async () => { await api.send('/admin/thresholds', body, 'PUT'); meta.reload(); return 'Thresholds saved.' })
  }
  return (
    <div className="space-y-4">
      <h1>Reports and settings</h1>
      <ErrorNote message={error} />
      {message && <p role="status" className="rounded-md bg-white p-3 text-sm">{message}</p>}
      <section className="panel">
        <h3 className="mb-2">Export</h3>
        <table><tbody>{REPORTS.map(([kind, name]) => (
          <tr key={kind}><td>{name}</td><td className="text-right">{['csv', 'pdf'].map((f) => <button key={f} className="btn-plain ml-2" onClick={() => guard(() => api.download(`/admin/export/${kind}.${f}`, `reviewintel-${kind}.${f}`))}>{f.toUpperCase()}</button>)}</td></tr>
        ))}</tbody></table>
      </section>
      <section className="panel">
        <h3>Import reviews</h3>
        <p className="mb-2 text-sm text-muted">CSV or Excel with a body column, plus product_id or exact name and brand. Optional: rating, date, author, source, source_url, is_synthetic. Try backend/data/sample_reviews.csv.</p>
        <input type="file" accept=".csv,.xlsx" className="field" aria-label="Dataset file" onChange={(e) => {
          const file = e.target.files?.[0]
          if (file) guard(async () => {
            const r = await api.upload<{ added: number; duplicates: number; skipped: number; problems: string[] }>('/admin/import', file)
            return `Added ${r.added}, already present ${r.duplicates}, skipped ${r.skipped}. ${r.problems.join('. ')}`
          })
          e.target.value = ''
        }} />
      </section>
      <section className="panel">
        <h3>Evidence thresholds</h3>
        <p className="mb-2 text-sm text-muted">Guidance for readers, not a statistical guarantee. Below the first number a product shows as insufficient evidence.</p>
        {meta.data && (
          <form onSubmit={save} className="flex flex-wrap items-end gap-3">
            {LEVELS.map(([key, label]) => <label key={key}><span className="label">{label}</span><input name={key} type="number" min={2} required className="field !w-40" defaultValue={meta.data!.thresholds[key]} /></label>)}
            <button className="btn">Save thresholds</button>
          </form>
        )}
      </section>
      <section className="panel overflow-x-auto">
        <h3 className="mb-2">Audit log</h3>
        <table><tbody>{log.data?.map((a, i) => <tr key={i}><td>{a.at.slice(0, 16).replace('T', ' ')}</td><td>{a.by}</td><td>{a.action}</td><td>{a.detail}</td></tr>)}</tbody></table>
      </section>
    </div>
  )
}
