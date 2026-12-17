import { Search } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Loading, ProductRow, SentimentBar, TickStrip } from '../components/ui'
import { useData } from '../lib/api'
import { useAuth } from '../lib/auth'
import type { Product, ProductCard } from '../lib/types'

interface HomeData {
  trending: ProductCard[]; newest: ProductCard[]; most_reviewed: ProductCard[]; loved: ProductCard[]
  totals: { products: number; reviews: number; sample: number }
}

export function SearchForm({ categories, initial = { q: '', category: '' } }: { categories: string[]; initial?: { q: string; category: string } }) {
  const go = useNavigate()
  const [q, setQ] = useState(initial.q)
  const [category, setCategory] = useState(initial.category)
  const submit = (e: FormEvent) => { e.preventDefault(); go(`/explore?${new URLSearchParams({ q, category })}`) }
  return (
    <form onSubmit={submit} className="flex flex-col gap-2 sm:flex-row" role="search">
      <input className="field flex-1" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Product, brand or keyword" aria-label="Search products" />
      <select className="field sm:w-56" value={category} onChange={(e) => setCategory(e.target.value)} aria-label="Category">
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
    <Link to={`/product/${id}`} className="panel block hover:border-ink">
      <p className="text-sm text-muted">Most reviewed right now</p>
      <h3 className="mb-3">{data.name}</h3>
      <TickStrip ticks={data.ticks} height={28} />
      <p className="mt-2 text-sm text-muted">One mark for each of {data.stats.total} reviews, oldest first.</p>
      <div className="mt-3"><SentimentBar stats={data.stats} /></div>
    </Link>
  )
}

export default function Home() {
  const { user } = useAuth()
  const go = useNavigate()
  const { data, error } = useData<HomeData>('/home')
  const meta = useData<{ categories: string[] }>('/meta').data
  const followed = user?.categories ?? []
  const mine = useData<ProductCard[]>('/products').data?.filter((p) => followed.includes(p.category)).slice(0, 4)
  const [url, setUrl] = useState('')
  if (!data) return <Loading error={error} />

  const sections: [string, ProductCard[]][] = [
    ...(mine?.length ? [['In categories you follow', mine] as [string, ProductCard[]]] : []),
    ['Trending this month', data.trending], ['Recently added', data.newest],
    ['Most reviewed', data.most_reviewed], ['Highest share of positive reviews', data.loved],
  ]
  return (
    <div className="space-y-12">
      <section className="grid items-start gap-10 lg:grid-cols-[1.15fr_1fr]">
        <div className="space-y-5">
          <h1>What people actually thought, before you buy.</h1>
          <p className="max-w-[55ch] text-muted">Search a product or paste its link. Every summary shows how many reviews are behind it and lets you read them.</p>
          <SearchForm categories={meta?.categories ?? []} />
          <form className="rounded-lg bg-wash p-4" onSubmit={(e) => { e.preventDefault(); go(`/add?url=${encodeURIComponent(url)}`) }}>
            <label className="label" htmlFor="link">Paste a product link to analyse it</label>
            <div className="flex gap-2">
              <input id="link" type="url" required className="field" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://" />
              <button className="btn">Analyse</button>
            </div>
          </form>
          <p className="text-sm text-muted">{data.totals.products} products and {data.totals.reviews} approved reviews.
            {data.totals.sample > 0 && ` ${data.totals.sample} of the reviews are sample data for demonstration.`}</p>
        </div>
        {data.most_reviewed[0] && <Featured id={data.most_reviewed[0].id} />}
      </section>
      <div className="grid gap-10 md:grid-cols-2">
        {sections.map(([name, items]) => (
          <section key={name}>
            <h2 className="mb-2">{name}</h2>
            {items.map((p) => <ProductRow key={p.id} product={p} />)}
          </section>
        ))}
      </div>
    </div>
  )
}
