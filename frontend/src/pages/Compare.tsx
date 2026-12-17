import { Check, Plus, X } from 'lucide-react'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Trend } from '../components/charts'
import { Loading, SampleTag, SentimentBar, Stars, Thumb } from '../components/ui'
import { useData } from '../lib/api'
import { money } from '../lib/format'
import type { Bucket, Point, ProductCard } from '../lib/types'

type Item = ProductCard & {
  quality: [number, number] | null; value: [number, number] | null; loved: Point[]; disliked: Point[]; timeline: Bucket[]
  specs: { name: string; value: string }[]; variants: string[]
}
type Row = [string, (i: Item) => React.ReactNode]

const points = (list: Point[]) => list.length
  ? <ul className="space-y-0.5">{list.map((p) => <li key={p.aspect}>{p.aspect} <span className="text-muted">({p.count})</span></li>)}</ul>
  : <span className="text-muted">Not enough data</span>
const missing = <span className="text-muted">Not listed</span>

function Results({ ids }: { ids: string[] }) {
  const { data, error } = useData<{ items: Item[]; summary: string }>(`/compare?ids=${ids.join(',')}`)
  if (!data) return <Loading error={error} />
  const { items } = data
  const specNames = [...new Set(items.flatMap((i) => i.specs.map((s) => s.name)))]
  const groups: [string, Row[]][] = [
    ['Price and ratings', [
      ['Price', (i) => <b>{money(i.price, i.currency)}</b>],
      ['Average rating', (i) => i.stats.average_rating ? <span className="flex flex-wrap items-center gap-2"><Stars value={Math.round(i.stats.average_rating)} />{i.stats.average_rating}</span> : 'Not rated'],
      ['Reviews', (i) => <>{i.stats.total} <span className="text-muted">({i.evidence.toLowerCase()})</span></>],
      ['Product quality', (i) => i.quality ? `${i.quality[0]} of 5, from ${i.quality[1]}` : 'No ratings'],
      ['Value for money', (i) => i.value ? `${i.value[0]} of 5, from ${i.value[1]}` : 'No ratings'],
    ]],
    ['What reviewers felt', [
      ['Sentiment mix', (i) => <SentimentBar stats={i.stats} legend={false} />],
      ['Positive', (i) => <span className="text-pos">{i.stats.positive} ({i.stats.percent.positive}%)</span>],
      ['Negative', (i) => <span className="text-neg">{i.stats.negative} ({i.stats.percent.negative}%)</span>],
      ['Most appreciated', (i) => points(i.loved)],
      ['Common complaints', (i) => points(i.disliked)],
    ]],
    ['Product attributes', [
      ['Brand', (i) => i.brand || missing], ['Category', (i) => i.category],
      ...specNames.map((n): Row => [n, (i) => i.specs.find((s) => s.name === n)?.value ?? missing]),
      ['Variants', (i) => i.variants.join(', ') || missing],
    ]],
  ]
  return (
    <>
      <p className="rounded-xl bg-wash p-4">{data.summary}</p>
      <div className="overflow-x-auto rounded-xl border border-line">
        {/* The label column stays in place while products scroll sideways on small screens. */}
        <table className="table-fixed" style={{ minWidth: `${6 + items.length * 8.5}rem` }}>
          <thead>
            <tr>
              <th className="sticky left-0 w-24 bg-white sm:w-36" />
              {items.map((i) => (
                <th key={i.id} className="!whitespace-normal !text-ink">
                  <Link to={`/product/${i.id}`} className="flex flex-col items-start gap-2 hover:text-brand"><Thumb product={i} size={72} /><span>{i.name}</span>{i.is_synthetic && <SampleTag />}</Link>
                </th>
              ))}
            </tr>
          </thead>
          {groups.map(([group, rows]) => (
            <tbody key={group}>
              <tr><th colSpan={items.length + 1} className="bg-wash !text-ink"><span className="sticky left-3">{group}</span></th></tr>
              {rows.map(([name, cell]) => (
                <tr key={name}><th className="sticky left-0 bg-white !whitespace-normal">{name}</th>{items.map((i) => <td key={i.id} className="break-words">{cell(i)}</td>)}</tr>
              ))}
            </tbody>
          ))}
        </table>
      </div>
      <section>
        <h2 className="mb-3">Reviews over the last six months</h2>
        <div className="grid gap-4 md:grid-cols-2">{items.map((i) => <div key={i.id} className="panel min-w-0"><h3 className="mb-2">{i.name}</h3><Trend data={i.timeline} /></div>)}</div>
      </section>
    </>
  )
}

export default function Compare() {
  const [params, setParams] = useSearchParams()
  const all = useData<ProductCard[]>('/products').data
  const [q, setQ] = useState('')
  const [open, setOpen] = useState<boolean | null>(null)
  if (!all) return <Loading />
  const ids = [...new Set((params.get('ids') ?? '').split(','))].filter((id) => all.some((p) => String(p.id) === id)).slice(0, 4)
  const picked = ids.map((id) => all.find((p) => String(p.id) === id)!)
  const set = (next: string[]) => setParams(next.length ? { ids: next.join(',') } : {}, { replace: true })
  // Once the picker is in use it stays open until Done, so a third or fourth product is one click away.
  const toggle = (id: string) => (setOpen(true), set(ids.includes(id) ? ids.filter((x) => x !== id) : [...ids, id]))
  const choosing = open ?? ids.length < 2
  const matches = all.filter((p) => `${p.name} ${p.brand} ${p.category}`.toLowerCase().includes(q.toLowerCase()))

  return (
    <div className="space-y-5">
      <h1>Compare products</h1>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {[0, 1, 2, 3].map((n) => picked[n] ? (
          <div key={picked[n].id} className="panel relative flex items-center gap-3 !p-3">
            <Thumb product={picked[n]} size={48} />
            <p className="min-w-0 pr-5 text-sm font-semibold leading-tight">{picked[n].name}</p>
            <button className="absolute right-1.5 top-1.5 cursor-pointer text-muted hover:text-neg" onClick={() => set(ids.filter((x) => x !== String(picked[n].id)))} aria-label={`Remove ${picked[n].name}`}><X size={16} /></button>
          </div>
        ) : (
          <button key={`empty-${n}`} onClick={() => setOpen(true)} className="flex min-h-18 cursor-pointer items-center justify-center gap-2 rounded-lg border-2 border-dashed border-line text-sm text-muted hover:border-brand hover:text-brand"><Plus size={16} />Add product</button>
        ))}
      </div>

      {/* The picker is part of the page, so it pushes the table down instead of covering it. */}
      {choosing && (
        <section className="panel space-y-3" aria-label="Choose products">
          <div className="flex gap-2">
            <input className="field" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search by name, brand or category" aria-label="Search products to compare" />
            <button className="btn" onClick={() => setOpen(false)}>Done</button>
          </div>
          <p className="text-sm text-muted">{ids.length} of 4 chosen</p>
          <ul className="grid max-h-80 gap-2 overflow-y-auto sm:grid-cols-2 lg:grid-cols-3">
            {matches.map((p) => {
              const on = ids.includes(String(p.id))
              return (
                <li key={p.id}>
                  <button aria-pressed={on} disabled={!on && ids.length >= 4} onClick={() => toggle(String(p.id))}
                    className={`flex w-full cursor-pointer items-center gap-3 rounded-lg border p-2 text-left disabled:opacity-40 ${on ? 'border-brand bg-brand/5' : 'border-line hover:border-ink'}`}>
                    <Thumb product={p} size={44} />
                    <span className="min-w-0 flex-1"><span className="block truncate text-sm font-semibold">{p.name}</span><span className="text-xs text-muted">{p.stats.total} reviews</span></span>
                    {on && <Check size={18} className="text-brand" />}
                  </button>
                </li>
              )
            })}
          </ul>
        </section>
      )}
      {ids.length < 2 ? <p className="text-muted">Choose at least two products to see them side by side.</p> : <Results key={ids.join()} ids={ids} />}
    </div>
  )
}
