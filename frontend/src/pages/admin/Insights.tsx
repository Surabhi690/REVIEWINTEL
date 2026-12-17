import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Stacked } from '../../components/charts'
import { Empty, Loading } from '../../components/ui'
import { api, useData } from '../../lib/api'
import { ago } from '../../lib/format'
import type { AspectRow } from '../../lib/types'

export function Aspects() {
  const { data, error } = useData<{
    aspects: string[]; overall: AspectRow[]; topics: { terms: string[]; size: number }[]
    rows: { id: number; name: string; cells: Record<string, { positive: number; negative: number }> }[]
  }>('/admin/aspects')
  if (!data) return <Loading error={error} />
  return (
    <div className="space-y-4">
      <h1>Aspect sentiment</h1>
      <section className="panel overflow-x-auto">
        <h3>Heatmap</h3>
        <p className="mb-3 text-sm text-muted">Each cell shows positive / negative mentions. Greener means mostly praise, redder mostly complaints. Click to read the complaints.</p>
        <table className="!w-auto">
          <thead><tr><th>Product</th>{data.aspects.map((a) => <th key={a} className="!whitespace-normal !text-xs">{a}</th>)}</tr></thead>
          <tbody>{data.rows.map((r) => (
            <tr key={r.id}><th className="!font-medium !text-ink">{r.name}</th>
              {data.aspects.map((a) => {
                const c = r.cells[a]
                const total = c ? c.positive + c.negative : 0
                if (!total) return <td key={a} className="text-center text-muted">–</td>
                const share = c.positive / total
                const strength = Math.min(0.85, 0.12 + Math.abs(share - 0.5) * 1.2)
                return <td key={a} className="text-center tabular-nums" style={{ background: share >= 0.5 ? `rgba(20,121,90,${strength})` : `rgba(192,63,43,${strength})`, color: strength > 0.5 ? '#fff' : undefined }}>
                  <Link to={`/admin/reviews?product_id=${r.id}&aspect=${encodeURIComponent(a)}&polarity=negative`}>{c.positive} / {c.negative}</Link></td>
              })}
            </tr>
          ))}</tbody>
        </table>
      </section>
      <section className="panel"><h3 className="mb-3">Mentions across all products</h3><Stacked data={data.overall} name="aspect" keys={['positive', 'neutral', 'negative']} /></section>
      <section className="panel"><h3 className="mb-2">Topics found in complaints (NMF)</h3>
        <ul className="text-sm">{data.topics.map((t, i) => <li key={i} className="border-b border-line py-1.5">{t.terms.join(', ')} <span className="text-muted">({t.size} sentences)</span></li>)}</ul></section>
    </div>
  )
}

interface Insight {
  id: number; product_id: number; product: string; title: string; explanation: string; metrics: Record<string, number>
  review_count: number; period: string; severity: 'high' | 'medium' | 'low'; action: string; generated_at: string
  examples: { id: number; body: string; date: string | null }[]
}

export function Intelligence() {
  const { data, error, reload } = useData<Insight[]>('/admin/insights')
  const [severity, setSeverity] = useState('')
  const [busy, setBusy] = useState(false)
  if (!data) return <Loading error={error} />
  const shown = data.filter((i) => !severity || i.severity === severity)
  const tone = { high: 'border-l-neg', medium: 'border-l-mix', low: 'border-l-pos' }
  return (
    <div className="space-y-4">
      <h1>AI intelligence centre</h1>
      <div className="flex flex-wrap items-center gap-2">
        <button className="btn" disabled={busy} onClick={async () => { setBusy(true); await api.send('/admin/insights/generate'); reload(); setBusy(false) }}>{busy ? 'Working…' : 'Regenerate insights'}</button>
        <select className="field !w-auto" value={severity} onChange={(e) => setSeverity(e.target.value)} aria-label="Severity">
          <option value="">All severities</option><option value="high">High</option><option value="medium">Medium</option><option value="low">Low</option>
        </select>
        {data[0] && <span className="text-sm text-muted">Generated {data[0].generated_at.slice(0, 10)}</span>}
      </div>
      {shown.length === 0 && <Empty>No insights yet. They appear once products have enough dated reviews.</Empty>}
      {shown.map((i) => (
        <article key={i.id} className={`panel border-l-4 ${tone[i.severity]}`}>
          <h3>{i.title}</h3>
          <p className="text-sm text-muted">{i.severity} severity, {i.period.toLowerCase()}, {i.review_count} supporting reviews, <Link className="link" to={`/admin/products/${i.product_id}`}>{i.product}</Link></p>
          <p className="mt-2">{i.explanation}</p>
          <p className="mt-1 text-sm text-muted">{Object.entries(i.metrics).map(([k, v]) => `${k.replaceAll('_', ' ')}: ${v}`).join(', ')}</p>
          <p className="mt-2 text-sm"><b>Suggested action:</b> {i.action}</p>
          <details className="mt-2 text-sm"><summary className="cursor-pointer text-brand">Supporting reviews</summary>
            {i.examples.map((e) => <p key={e.id} className="border-b border-line py-1.5">#{e.id} ({ago(e.date)}): {e.body}</p>)}</details>
        </article>
      ))}
    </div>
  )
}
