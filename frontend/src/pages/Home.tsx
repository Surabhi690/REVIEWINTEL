import { Link2, Search, ThumbsDown, ThumbsUp } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { CATEGORY, Loading, ProductGrid, SampleTag, SentimentBar, Thumb, TickStrip } from '../components/ui'
import { useData } from '../lib/api'
import { useAuth } from '../lib/auth'
import { ago } from '../lib/format'
import type { Product, ProductCard } from '../lib/types'

interface HomeData {
  trending: ProductCard[]; newest: ProductCard[]; most_reviewed: ProductCard[]; loved: ProductCard[]
  recently_reviewed: (ProductCard & { last_review: { body: string; date: string; is_synthetic: boolean } })[]
  highlights: { kind: 'positive' | 'negative'; aspect: string; count: number; total: number; id: number; name: string }[]
  categories: { name: string; count: number }[]
  totals: { products: number; reviews: number; sample: number }
}

export function SearchForm({ categories, initial = { q: '', category: '' } }: { categories: string[]; initial?: { q: string; category: string } }) {
  const go = useNavigate()
  const [q, setQ] = useState(initial.q)
  const [category, setCategory] = useState(initial.category)
  const submit = (e: FormEvent) => { e.preventDefault(); go(`/explore?${new URLSearchParams({ q, category })}`) }
  return (
    <form onSubmit={submit} className="flex flex-col gap-2 rounded-xl border border-line bg-white p-2 sm:flex-row" role="search">
      <input className="field flex-1 !border-0" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Product, brand or keyword" aria-label="Search products" />
      <select className="field !border-0 !bg-wash sm:w-52" value={category} onChange={(e) => setCategory(e.target.value)} aria-label="Category">
        <option value="">All categories</option>{categories.map((c) => <option key={c}>{c}</option>)}
      </select>
      <button className="btn"><Search size={16} /> Search</button>
    </form>
  )
}

function Featured({ id }: { id: number }) {
  const { data } = useData<Product>(`/products/${id}`)
  if (!data) return null
  return (
    <Link to={`/product/${id}`} className="block rounded-2xl border border-line bg-white p-6 shadow-xl transition-shadow hover:shadow-2xl">
      <div className="mb-4 flex items-center gap-3">
        <Thumb product={data} size={56} />
        <div><p className="text-sm text-muted">Most reviewed right now</p><h3>{data.name}</h3>{data.is_synthetic && <SampleTag />}</div>
      </div>
      <TickStrip ticks={data.ticks} height={26} />
      <p className="mt-2 text-sm text-muted">One mark for each of {data.stats.total} reviews, oldest first.</p>
      <div className="mt-3"><SentimentBar stats={data.stats} /></div>
    </Link>
  )
}

const Section = ({ title, note, to, children }: { title: string; note?: string; to?: string; children: React.ReactNode }) => (
  <section>
    <div className="mb-4 flex items-end justify-between gap-4">
      <div><h2 className="!text-2xl">{title}</h2>{note && <p className="text-sm text-muted">{note}</p>}</div>
      {to && <Link className="link shrink-0 text-sm" to={to}>See all products</Link>}
    </div>
    {children}
  </section>
)

export default function Home() {
  const { user } = useAuth()
  const go = useNavigate()
  const { data, error } = useData<HomeData>('/home')
  const followed = user?.categories ?? []
  const all = useData<ProductCard[]>('/products').data
  const [url, setUrl] = useState('')
  if (!data) return <Loading error={error} />
  const mine = all?.filter((p) => followed.includes(p.category)).slice(0, 4) ?? []
  const used = data.categories.filter((c) => c.count > 0)

  return (
    <div className="space-y-14">
      {/* The hero band runs edge to edge while its content stays on the page grid. */}
      <section className="-mt-8 bg-wash py-12 [box-shadow:0_0_0_100vmax_var(--color-wash)] [clip-path:inset(0_-100vmax)]">
        <div className="grid items-center gap-10 lg:grid-cols-[1.15fr_1fr]">
          <div className="space-y-5">
            <h1 className="!text-4xl sm:!text-5xl">What people actually thought, before you buy.</h1>
            <p className="max-w-[52ch] text-lg text-muted">Every summary shows how many reviews are behind it, and lets you read each one.</p>
            <SearchForm categories={data.categories.map((c) => c.name)} />
            <form onSubmit={(e) => { e.preventDefault(); go(`/add?url=${encodeURIComponent(url)}`) }}>
              <label className="label flex items-center gap-2" htmlFor="link"><Link2 size={16} />Have a link? Paste it to analyse the product</label>
              <div className="flex gap-2">
                <input id="link" type="url" required className="field" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://" />
                <button className="btn !bg-ink">Analyse</button>
              </div>
            </form>
            <p className="text-sm text-muted">{data.totals.products} products and {data.totals.reviews} approved reviews.
              {data.totals.sample > 0 && ` ${data.totals.sample} of the reviews are synthetic sample data, made up for demonstration.`}</p>
          </div>
          {data.most_reviewed[0]?.stats.total > 0 && <Featured id={data.most_reviewed[0].id} />}
        </div>
      </section>

      <Section title="Browse by category">
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-8">
          {used.map(({ name, count }) => {
            const { icon: Icon, tint } = CATEGORY[name] ?? CATEGORY.Other
            return (
              <Link key={name} to={`/explore?category=${encodeURIComponent(name)}`} style={{ background: tint }} className="flex flex-col gap-2 rounded-xl p-3 hover:shadow-md">
                <Icon size={24} strokeWidth={1.5} /><span className="text-sm font-semibold leading-tight">{name}</span>
                <span className="text-xs text-muted">{count} {count === 1 ? 'product' : 'products'}</span>
              </Link>
            )
          })}
        </div>
      </Section>

      {mine.length > 0 && <Section title="In categories you follow"><ProductGrid items={mine} /></Section>}
      <Section title="Trending this month" note="Most reviewed in the last 30 days" to="/explore"><ProductGrid items={data.trending} /></Section>

      {data.highlights.length > 0 && (
        <Section title="What customers are saying" note={`The most frequent praise and complaints across products${data.totals.sample > 0 ? ', counted from reviews that include synthetic sample data' : ''}`}>
          <div className="grid gap-4 md:grid-cols-2">
            {(['positive', 'negative'] as const).map((kind) => (
              <div key={kind} className="panel">
                <h3 className={`mb-2 flex items-center gap-2 ${kind === 'positive' ? 'text-pos' : 'text-neg'}`}>
                  {kind === 'positive' ? <ThumbsUp size={18} /> : <ThumbsDown size={18} />}{kind === 'positive' ? 'Most praised' : 'Most complained about'}</h3>
                {data.highlights.filter((h) => h.kind === kind).map((h) => (
                  <Link key={h.id} to={`/product/${h.id}`} className="flex items-center justify-between gap-3 border-b border-line py-3 last:border-0 hover:text-brand">
                    <span><b>{h.aspect}</b><span className="block text-sm text-muted">{h.name}</span></span>
                    <span className="shrink-0 text-sm text-muted">{h.count} of {h.total} reviews</span>
                  </Link>
                ))}
              </div>
            ))}
          </div>
        </Section>
      )}

      <Section title="Recently reviewed">
        <div className="grid gap-4 md:grid-cols-2">
          {data.recently_reviewed.map((p) => (
            <Link key={p.id} to={`/product/${p.id}`} className="panel flex gap-4 !p-4 hover:border-ink">
              <Thumb product={p} size={72} />
              <div className="min-w-0">
                <p className="truncate font-semibold">{p.name}</p>
                <p className="line-clamp-2 text-sm">“{p.last_review.body}”</p>
                <p className="mt-1 flex items-center gap-2 text-sm text-muted">{ago(p.last_review.date)}{p.last_review.is_synthetic && <SampleTag />}</p>
              </div>
            </Link>
          ))}
        </div>
      </Section>

      <Section title="Highest share of positive reviews" note="Products with at least a few reviews" to="/explore"><ProductGrid items={data.loved} /></Section>
      <Section title="Recently added"><ProductGrid items={data.newest} /></Section>
    </div>
  )
}
