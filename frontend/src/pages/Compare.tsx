import { X } from 'lucide-react'
import { Link, useSearchParams } from 'react-router-dom'
import { Trend } from '../components/charts'
import { Empty, Loading, SentimentBar } from '../components/ui'
import { useData } from '../lib/api'
import { money } from '../lib/format'
import type { Bucket, Point, ProductCard } from '../lib/types'

type Item = ProductCard & { quality: [number, number] | null; value: [number, number] | null; loved: Point[]; disliked: Point[]; timeline: Bucket[] }

function Table({ ids }: { ids: string[] }) {
  const { data, error } = useData<{ items: Item[]; summary: string }>(`/compare?ids=${ids.join(',')}`)
  if (!data) return <Loading error={error} />
  const rows: [string, (i: Item) => React.ReactNode][] = [
    ['Price', (i) => money(i.price, i.currency)],
    ['Average rating', (i) => i.stats.average_rating ?? 'Not rated'],
    ['Review count', (i) => `${i.stats.total} (${i.evidence.toLowerCase()})`],
    ['Positive', (i) => `${i.stats.positive} (${i.stats.percent.positive}%)`],
    ['Negative', (i) => `${i.stats.negative} (${i.stats.percent.negative}%)`],
    ['Sentiment mix', (i) => <SentimentBar stats={i.stats} legend={false} />],
    ['Product quality', (i) => i.quality ? `${i.quality[0]} of 5 from ${i.quality[1]}` : 'No ratings'],
    ['Value for money', (i) => i.value ? `${i.value[0]} of 5 from ${i.value[1]}` : 'No ratings'],
    ['Most appreciated', (i) => i.loved.map((p) => `${p.aspect} (${p.count})`).join(', ') || 'Not enough data'],
    ['Common complaints', (i) => i.disliked.map((p) => `${p.aspect} (${p.count})`).join(', ') || 'Not enough data'],
    ['Last six months', (i) => <div className="min-w-56"><Trend data={i.timeline} /></div>],
  ]
  return (
    <>
      <p className="rounded-lg bg-wash p-4">{data.summary}</p>
      <div className="overflow-x-auto">
        <table>
          <thead><tr><th />{data.items.map((i) => <th key={i.id} className="!whitespace-normal"><Link className="link" to={`/product/${i.id}`}>{i.name}</Link></th>)}</tr></thead>
          <tbody>{rows.map(([name, cell]) => <tr key={name}><th>{name}</th>{data.items.map((i) => <td key={i.id}>{cell(i)}</td>)}</tr>)}</tbody>
        </table>
      </div>
    </>
  )
}

export default function Compare() {
  const [params, setParams] = useSearchParams()
  const ids = (params.get('ids') ?? '').split(',').filter(Boolean)
  const all = useData<ProductCard[]>('/products').data ?? []
  const set = (next: string[]) => setParams(next.length ? { ids: next.join(',') } : {})
  return (
    <div className="space-y-5">
      <h1>Compare products</h1>
      <div className="flex flex-wrap items-center gap-2">
        {ids.map((id) => <button key={id} className="btn-plain" onClick={() => set(ids.filter((x) => x !== id))}>{all.find((p) => p.id === +id)?.name ?? id}<X size={14} aria-label="Remove" /></button>)}
        {ids.length < 4 && (
          <select className="field !w-auto" value="" aria-label="Add a product to compare" onChange={(e) => set([...ids, e.target.value])}>
            <option value="">Add a product…</option>{all.filter((p) => !ids.includes(String(p.id))).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
        )}
      </div>
      {ids.length < 2 ? <Empty>Pick at least two products.</Empty> : <Table key={ids.join()} ids={ids} />}
    </div>
  )
}
