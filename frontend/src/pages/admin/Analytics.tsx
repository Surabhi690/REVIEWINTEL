import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { Counts, Stacked, Trend } from '../../components/charts'
import ReviewCard from '../../components/ReviewCard'
import { Avatar, Empty, Loading, SentimentBar, Stat, Thumb, title } from '../../components/ui'
import { api, useData } from '../../lib/api'
import { dayTime, localDate } from '../../lib/format'
import type { Bucket, Label, Product, ProductCard, Review, Stats } from '../../lib/types'

const KINDS: Label[] = ['positive', 'negative', 'neutral', 'mixed']
const reviewsLink = (q: Record<string, string | number>) => `/admin/reviews?${new URLSearchParams(q as Record<string, string>)}`

function SentimentStats({ stats, filter = {} }: { stats: Stats; filter?: Record<string, string | number> }) {
  return (
    <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
      {KINDS.map((k) => <Stat key={k} label={`${title(k)} reviews`} value={stats[k]} note={`${stats.percent[k]}% of ${stats.total}`} to={reviewsLink({ ...filter, sentiment: k })} />)}
    </div>
  )
}

function Attention() {
  const { data } = useData<{
    statuses: { pending: number; approved: number; rejected: number; flagged: number }; reported: number; high_insights: number
    activity: { name: string; avatar_url: string; text: string; at: string }[]
  }>('/admin/attention')
  if (!data) return null
  const rows: [string, number, string][] = [
    ['Reviews waiting for approval', data.statuses.pending, '/admin/reviews?status=pending'],
    ['Reviews reported by customers', data.reported, '/admin/reviews?queue=reported'],
    ['Reviews flagged for inspection', data.statuses.flagged, '/admin/reviews?status=flagged'],
    ['High severity insights', data.high_insights, '/admin/intelligence'],
  ]
  return (
    <div className="grid gap-4 xl:grid-cols-2">
      <section className="panel">
        <h3 className="mb-2">Notifications</h3>
        {rows.map(([name, n, to]) => (
          <Link key={name} to={to} className="flex justify-between border-b border-line py-2.5 text-sm last:border-0 hover:text-brand">
            {name}<b className={n ? 'rounded-full bg-mix/20 px-2' : 'text-muted'}>{n}</b></Link>
        ))}
        <p className="mt-2 text-sm text-muted">{data.statuses.approved} approved, {data.statuses.rejected} rejected.</p>
      </section>
      <section className="panel">
        <h3 className="mb-2">Recent customer activity</h3>
        {data.activity.length === 0 && <p className="text-sm text-muted">No customer activity yet.</p>}
        {data.activity.map((a, i) => (
          <div key={i} className="flex items-center gap-2 border-b border-line py-1.5 text-sm last:border-0">
            <Avatar person={a} size={24} /><span className="min-w-0 flex-1 truncate"><b>{a.name}</b>: {a.text.toLowerCase().replace('your ', 'their ')}</span>
            <span className="shrink-0 text-muted">{dayTime(a.at)}</span>
          </div>
        ))}
      </section>
    </div>
  )
}

const Box = ({ name, children }: { name: string; children: React.ReactNode }) => (
  <section className="panel min-w-0"><h3 className="mb-3">{name}</h3>{children}</section>
)

export function Overview() {
  const { data, error } = useData<{
    stats: Stats; products: number; customers: number; pending: number; ratings: object[]; monthly: Bucket[]; daily: Bucket[]
    categories: (Stats & { category: string })[]; by_product: (Stats & { name: string })[]; recent: Review[]
  }>('/admin/overview')
  if (!data) return <Loading error={error} />
  const s = data.stats
  return (
    <div className="space-y-4">
      <h1>Overview</h1>
      {s.sample > 0 && <p className="text-sm text-muted">{s.sample} of {s.total} reviews are synthetic sample data.</p>}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Reviews received" value={s.total} to="/admin/reviews" />
        <Stat label="Products" value={data.products} to="/admin/products" />
        <Stat label="Registered customers" value={data.customers} />
        <Stat label="Pending moderation" value={data.pending} to="/admin/reviews?status=pending" />
      </div>
      <Attention />
      <SentimentStats stats={s} />
      <Box name="Overall sentiment"><SentimentBar stats={s} /></Box>
      <div className="grid gap-4 xl:grid-cols-2">
        <Box name="Review volume by month"><Trend data={data.monthly} /></Box>
        <Box name="Daily, last 30 days"><Trend data={data.daily} /></Box>
        <Box name="Positive against negative"><Trend data={data.monthly} lines /></Box>
        <Box name="Rating distribution"><Counts data={data.ratings} x="rating" /></Box>
        <Box name="Products with most reviews"><Stacked data={data.by_product} name="name" /></Box>
        <Box name="Sentiment by category"><Stacked data={data.categories} name="category" /></Box>
      </div>
      <Box name="Latest feedback">{data.recent.map((r) => <ReviewCard key={r.id} review={{ ...r, mine: false }} showProduct />)}</Box>
    </div>
  )
}

export function Sentiment() {
  const [product, setProduct] = useState('0')
  const [days, setDays] = useState(30)
  const products = useData<ProductCard[]>('/admin/products').data ?? []
  const end = new Date()
  const start = new Date(end.getTime() - (days - 1) * 86400000)
  const all = useData<{ total: number }>('/admin/reviews?size=1')
  const period = useData<{ current: Stats; previous: Stats }>(`/admin/timeline?product_id=${product}&start=${localDate(start)}&end=${localDate(end)}`)
  const overview = useData<{ stats: Stats; monthly: Bucket[] }>('/admin/overview')
  const one = useData<Product>(product === '0' ? '/products/' + (products[0]?.id ?? 1) : `/products/${product}`)
  const picked = products.find((p) => String(p.id) === product)
  const stats = product === '0' ? overview.data?.stats : picked?.stats
  if (!stats || !period.data || !all.data) return <Loading error={period.error || overview.error} />
  const filter: Record<string, string> = product === '0' ? {} : { product_id: product }
  const { current, previous } = period.data
  return (
    <div className="space-y-4">
      <h1>Customer sentiment monitor</h1>
      <div className="flex flex-wrap gap-2">
        <select className="field !w-auto" value={product} onChange={(e) => setProduct(e.target.value)} aria-label="Product">
          <option value="0">All products</option>{products.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
        </select>
        <select className="field !w-auto" value={days} onChange={(e) => setDays(+e.target.value)} aria-label="Comparison period">
          {[7, 30, 90, 180].map((d) => <option key={d} value={d}>Last {d} days against the {d} before</option>)}
        </select>
      </div>
      <p className="text-sm text-muted">{stats.total} reviews. Positive to negative ratio {stats.ratio ?? 'not available (no negatives)'}.</p>
      <SentimentStats stats={stats} filter={filter} />
      <Box name="Distribution"><SentimentBar stats={stats} /></Box>
      <Box name="Change over time">
        <table>
          <thead><tr><th>Sentiment</th><th>This period</th><th>Previous</th><th>Change in share</th></tr></thead>
          <tbody>{KINDS.map((k) => (
            <tr key={k}><th>{title(k)}</th><td>{current[k]} of {current.total}</td><td>{previous[k]} of {previous.total}</td>
              <td>{current.total && previous.total ? `${(current.percent[k] - previous.percent[k]).toFixed(1)} points` : 'Not enough data'}</td></tr>
          ))}</tbody>
        </table>
      </Box>
      <Box name={product === '0' ? 'Positive against negative, all products' : 'Positive against negative, approved reviews'}>
        <Trend data={(product === '0' ? overview.data?.monthly : one.data?.timeline) ?? []} lines />
      </Box>
    </div>
  )
}

interface TimelineData {
  today: Stats; this_week: Stats; this_month: Stats; last_3_months: Stats; older: Stats; undated: number
  current: Stats; previous: Stats; series: Bucket[]; spikes: { aspect: string; now: number; before: number }[]
  range: { start: string; end: string; days: number }; recent_negative: Review[]; recent_positive: Review[]
}

export function Timeline() {
  const [range, setRange] = useState({ start: '', end: '' })
  const query = new URLSearchParams(Object.entries(range).filter(([, v]) => v))
  const { data, error } = useData<TimelineData>(`/admin/timeline?${query}`)
  if (!data) return <Loading error={error} />
  const windows = [['Today', data.today], ['This week', data.this_week], ['This month', data.this_month], ['Last 3 months', data.last_3_months], ['Older', data.older]] as const
  return (
    <div className="space-y-4">
      <h1>Review timeline</h1>
      <p className="text-sm text-muted">Based on the date each review was originally written. Reviews without a date, left out: {data.undated}.</p>
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">{windows.map(([n, s]) => <Stat key={n} label={n} value={s.total} note={`${s.positive} positive, ${s.negative} negative`} />)}</div>
      <div className="flex flex-wrap items-end gap-3">
        {(['start', 'end'] as const).map((k) => (
          <label key={k}><span className="label">{title(k)} date</span><input type="date" className="field" value={range[k] || data.range[k]} onChange={(e) => setRange({ ...range, [k]: e.target.value })} /></label>
        ))}
        <p className="pb-2 text-sm">{data.current.total} reviews in {data.range.days} days, against {data.previous.total} in the {data.range.days} days before. Negative: {data.current.negative} against {data.previous.negative}.</p>
      </div>
      {error && <p className="text-sm text-neg">{error}</p>}
      {data.spikes.length > 0 ? (
        <ul className="rounded-lg border border-neg bg-white p-4 text-sm" role="alert">
          {data.spikes.map((s) => <li key={s.aspect}><b>{s.aspect} complaints jumped:</b> {s.now} in this period, {s.before} in the one before.</li>)}
        </ul>
      ) : <p className="text-sm">No sudden increase in complaints in this period.</p>}
      <Box name="Sentiment by date"><Trend data={data.series} /></Box>
      <div className="grid gap-4 xl:grid-cols-2">
        <Box name="Recent negative reviews">{data.recent_negative.length ? data.recent_negative.map((r) => <ReviewCard key={r.id} review={r} showProduct />) : <Empty>None in this period.</Empty>}</Box>
        <Box name="Recent positive reviews">{data.recent_positive.length ? data.recent_positive.map((r) => <ReviewCard key={r.id} review={r} showProduct />) : <Empty>None in this period.</Empty>}</Box>
      </div>
    </div>
  )
}

export function Products() {
  const { data, error, reload } = useData<ProductCard[]>('/admin/products')
  const [q, setQ] = useState('')
  const [category, setCategory] = useState('')
  const [sort, setSort] = useState('total')
  if (!data) return <Loading error={error} />
  const value = (p: ProductCard) => sort === 'negative' ? p.stats.negative : sort === 'rating' ? p.stats.average_rating ?? 0 : p.stats.total
  const rows = data.filter((p) => (!category || p.category === category) && `${p.name} ${p.brand}`.toLowerCase().includes(q.toLowerCase())).sort((a, b) => value(b) - value(a))
  return (
    <div className="space-y-4">
      <h1>Products</h1>
      <div className="flex flex-wrap gap-2">
        <input className="field !w-64" placeholder="Search products" aria-label="Search products" value={q} onChange={(e) => setQ(e.target.value)} />
        <select className="field !w-auto" value={category} onChange={(e) => setCategory(e.target.value)} aria-label="Category"><option value="">All categories</option>{[...new Set(data.map((p) => p.category))].map((c) => <option key={c}>{c}</option>)}</select>
        <select className="field !w-auto" value={sort} onChange={(e) => setSort(e.target.value)} aria-label="Sort by">
          <option value="total">Most reviews</option><option value="negative">Most negative reviews</option><option value="rating">Highest rating</option>
        </select>
      </div>
      <div className="panel overflow-x-auto !p-0">
        <table>
          <thead><tr>{['Product', 'Category', 'Total', 'Positive', 'Negative', 'Neutral', 'Mixed', 'Avg rating', 'Latest review', ''].map((h) => <th key={h}>{h}</th>)}</tr></thead>
          <tbody>{rows.map((p) => (
            <tr key={p.id}>
              <td><div className="flex min-w-56 items-center gap-2"><Thumb product={p} size={36} /><Link className="link" to={`/admin/products/${p.id}`}>{p.name}</Link></div></td><td>{p.category}</td><td>{p.stats.total}</td><td>{p.stats.positive}</td><td>{p.stats.negative}</td><td>{p.stats.neutral}</td><td>{p.stats.mixed}</td>
              <td>{p.stats.average_rating ?? 'None'}</td><td>{p.stats.latest ?? 'Unknown'}</td>
              <td className="whitespace-nowrap"><Link className="btn-plain mr-2" to={`/admin/products/${p.id}/edit`}>Edit</Link>
                <button className="btn-plain !text-neg" onClick={async () => { if (window.confirm(`Delete ${p.name} and all its reviews? This cannot be undone.`)) { await api.send(`/admin/products/${p.id}`, undefined, 'DELETE'); reload() } }}>Delete</button></td>
            </tr>
          ))}</tbody>
        </table>
      </div>
    </div>
  )
}

export function ProductAnalytics() {
  const { id } = useParams()
  const rows = useData<ProductCard[]>('/admin/products').data
  const approved = useData<Product>(`/products/${id}`)
  const row = rows?.find((p) => String(p.id) === id)
  if (!row || !approved.data) return <Loading error={approved.error} />
  const p = approved.data
  return (
    <div className="space-y-4">
      <h1>{p.name}</h1>
      <p className="text-sm text-muted">{row.stats.total} reviews received, {p.stats.total} approved. {row.evidence}. <Link className="link" to={`/product/${id}`}>Open the public page</Link></p>
      <SentimentStats stats={row.stats} filter={{ product_id: id! }} />
      <div className="grid gap-4 xl:grid-cols-2">
        <Box name="Approved reviews by month"><Trend data={p.timeline} /></Box>
        <Box name="Star ratings"><Counts data={p.ratings} x="rating" /></Box>
        <Box name="Aspects"><Stacked data={p.aspects} name="aspect" keys={['positive', 'neutral', 'negative']} /></Box>
        <Box name="Summary"><p>{p.verdict.summary}</p></Box>
      </div>
    </div>
  )
}
