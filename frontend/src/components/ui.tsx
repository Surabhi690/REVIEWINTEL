import { motion } from 'framer-motion'
import { Star } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { money } from '../lib/format'
import type { Label, ProductCard, Stats } from '../lib/types'

export const LABELS: Label[] = ['positive', 'mixed', 'neutral', 'negative']
export const COLOR: Record<Label, string> = { positive: '#14795a', mixed: '#d09413', neutral: '#a3abba', negative: '#c03f2b' }
export const title = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)

export function Loading({ error }: { error?: string }) {
  return error ? <ErrorNote message={error} /> : <p className="py-16 text-center text-sm text-muted" role="status">Loading…</p>
}

export const ErrorNote = ({ message }: { message: string }) =>
  message ? <p role="alert" className="rounded-md border border-neg/40 bg-neg/5 px-3 py-2 text-sm text-neg">{message}</p> : null

export const Empty = ({ children }: { children: ReactNode }) => (
  <div className="rounded-lg border border-dashed border-line p-8 text-center text-sm text-muted">{children}</div>
)

export const Badge = ({ label }: { label: Label }) => (
  <span className="inline-flex items-center gap-1.5 text-sm font-medium">
    <i className="h-2.5 w-2.5 rounded-full" style={{ background: COLOR[label] }} aria-hidden />
    {title(label)}
  </span>
)

export const SampleTag = () => (
  <span className="rounded border border-mix/60 bg-mix/10 px-1.5 py-px text-xs font-medium text-ink">Sample data</span>
)

export const Stars = ({ value }: { value: number | null }) =>
  value ? (
    <span className="inline-flex" role="img" aria-label={`${value} out of 5 stars`}>
      {[1, 2, 3, 4, 5].map((n) => <Star key={n} size={14} className={n <= value ? 'fill-ink text-ink' : 'text-line'} />)}
    </span>
  ) : <span className="text-sm text-muted">No rating</span>

/** One mark per review: the sample size is visible, not just the percentage. */
export function TickStrip({ ticks, height = 36 }: { ticks: Label[]; height?: number }) {
  if (!ticks.length) return <p className="text-sm text-muted">No reviews yet.</p>
  const counts = LABELS.map((l) => `${ticks.filter((t) => t === l).length} ${l}`).join(', ')
  return (
    <motion.div role="img" aria-label={`${ticks.length} reviews: ${counts}`} className="flex flex-wrap gap-[2px]"
      initial={{ clipPath: 'inset(0 100% 0 0)' }} animate={{ clipPath: 'inset(0 0% 0 0)' }} transition={{ duration: 0.7 }}>
      {ticks.map((t, i) => <i key={i} title={title(t)} style={{ background: COLOR[t], height, width: 4 }} className="rounded-[1px]" />)}
    </motion.div>
  )
}

export function SentimentBar({ stats, legend = true }: { stats: Stats; legend?: boolean }) {
  return (
    <div>
      <div className="flex h-2.5 overflow-hidden rounded-full bg-wash">
        {LABELS.map((l) => <div key={l} style={{ width: `${stats.percent[l]}%`, background: COLOR[l] }} />)}
      </div>
      {legend && (
        <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-sm">
          {LABELS.map((l) => <li key={l} className="flex items-center gap-1.5"><Badge label={l} /><span className="text-muted">{stats[l]} ({stats.percent[l]}%)</span></li>)}
        </ul>
      )}
    </div>
  )
}

export function Stat({ label, value, note, to }: { label: string; value: ReactNode; note?: string; to?: string }) {
  const body = (
    <div className={`panel h-full !p-4 ${to ? 'hover:border-ink' : ''}`}>
      <p className="text-sm text-muted">{label}</p>
      <p className="mt-1 font-display text-3xl font-bold tabular-nums">{value}</p>
      {note && <p className="mt-1 text-sm text-muted">{note}</p>}
    </div>
  )
  return to ? <Link to={to}>{body}</Link> : body
}

export function Thumb({ product, size = 64 }: { product: { name: string; image_url: string }; size?: number }) {
  return product.image_url ? (
    <img src={product.image_url} alt="" referrerPolicy="no-referrer" style={{ width: size, height: size }} className="shrink-0 rounded-md border border-line object-contain" />
  ) : (
    <div aria-hidden style={{ width: size, height: size, fontSize: size / 2.4 }} className="grid shrink-0 place-items-center rounded-md bg-wash font-display font-bold text-brand">
      {product.name.charAt(0)}
    </div>
  )
}

export function ProductRow({ product }: { product: ProductCard }) {
  const s = product.stats
  return (
    <Link to={`/product/${product.id}`} className="flex gap-3 border-b border-line py-3 hover:bg-wash">
      <Thumb product={product} />
      <div className="min-w-0 flex-1">
        <p className="truncate font-semibold">{product.name}</p>
        <p className="text-sm text-muted">{product.brand || 'Brand unknown'}, {money(product.price, product.currency)}</p>
        <div className="mt-1.5 flex items-center gap-3">
          <div className="w-28"><SentimentBar stats={s} legend={false} /></div>
          <span className="text-sm text-muted">{s.positive} of {s.total} positive</span>
        </div>
      </div>
    </Link>
  )
}
