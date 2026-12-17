import { motion } from 'framer-motion'
import { Backpack, Coffee, Droplets, Headphones, Heart, HeartPulse, Lamp, Package, Shirt, Sparkles, Star, type LucideIcon } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../lib/auth'
import { money } from '../lib/format'
import type { Label, ProductCard as ProductCardData, Stats } from '../lib/types'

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
  <span className="rounded border border-mix/60 bg-mix/10 px-1.5 py-px text-xs font-medium text-ink" title="Made up for demonstration">Synthetic sample</span>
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

export const CATEGORY: Record<string, { icon: LucideIcon; tint: string }> = {
  'Beauty and Skincare': { icon: Sparkles, tint: '#fbeef0' },
  'Fashion and Clothing': { icon: Shirt, tint: '#f3eefb' },
  Electronics: { icon: Headphones, tint: '#eaeefc' },
  'Home and Lifestyle': { icon: Lamp, tint: '#fbf3e2' },
  'Food and Beverages': { icon: Coffee, tint: '#f6ede5' },
  'Health and Wellness': { icon: HeartPulse, tint: '#e8f5ef' },
  'Personal Care': { icon: Droplets, tint: '#e6f4f7' },
  Accessories: { icon: Backpack, tint: '#eef1e6' },
  Other: { icon: Package, tint: '#f1f3f7' },
}

interface Pictured { name: string; image_url: string; category?: string }

/** The product photo, or a category picture when there is none or it fails to load. */
export function ProductImage({ product, className = '', iconSize = 28 }: { product: Pictured; className?: string; iconSize?: number }) {
  const [failed, setFailed] = useState('')
  const { icon: Icon, tint } = CATEGORY[product.category ?? 'Other'] ?? CATEGORY.Other
  return product.image_url && failed !== product.image_url ? (
    <img src={product.image_url} alt={product.name} referrerPolicy="no-referrer" onError={() => setFailed(product.image_url)} className={`bg-white object-contain ${className}`} />
  ) : (
    <div aria-hidden style={{ background: tint }} className={`grid place-items-center text-ink/55 ${className}`}>
      <Icon size={iconSize} strokeWidth={1.4} />
    </div>
  )
}

export const Thumb = ({ product, size = 64 }: { product: Pictured; size?: number }) => (
  <div style={{ width: size, height: size }} className="shrink-0 overflow-hidden rounded-md">
    <ProductImage product={product} className="h-full w-full" iconSize={size * 0.45} />
  </div>
)

const STATUS: Record<string, [string, string]> = {
  pending: ['Pending', 'bg-mix/15 border-mix/50'],
  approved: ['Approved', 'bg-pos/10 border-pos/40'],
  rejected: ['Rejected', 'bg-neg/10 border-neg/40'],
  flagged: ['Under inspection', 'bg-neg/5 border-neg/60 border-dashed'],
}

export const StatusBadge = ({ status }: { status: string }) => (
  <span className={`inline-block rounded-full border px-2.5 py-0.5 text-xs font-semibold ${STATUS[status]?.[1] ?? ''}`}>{STATUS[status]?.[0] ?? status}</span>
)

export function Avatar({ person, size = 36 }: { person: { name: string; avatar_url?: string }; size?: number }) {
  const initials = person.name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0].toUpperCase()).join('')
  return person.avatar_url ? (
    <img src={person.avatar_url} alt="" style={{ width: size, height: size }} className="shrink-0 rounded-full object-cover" />
  ) : (
    <span aria-hidden style={{ width: size, height: size, fontSize: size * 0.38 }} className="grid shrink-0 place-items-center rounded-full bg-brand font-semibold text-white">{initials}</span>
  )
}

export function SaveButton({ id, withText = false }: { id: number; withText?: boolean }) {
  const { user, toggleSaved } = useAuth()
  const go = useNavigate()
  const { pathname } = useLocation()
  const [busy, setBusy] = useState(false)
  if (user?.role === 'admin') return null
  const saved = !!user?.saved_ids?.includes(id)
  const click = async () => {
    if (!user) return go(`/login?next=${encodeURIComponent(pathname)}`)
    setBusy(true)
    await toggleSaved(id).finally(() => setBusy(false))
  }
  return (
    <button type="button" onClick={click} disabled={busy} aria-pressed={saved} aria-label={saved ? 'Remove from saved products' : 'Save product'}
      className={withText ? 'btn-plain' : 'grid h-9 w-9 cursor-pointer place-items-center rounded-full border border-line bg-white hover:border-ink'}>
      <Heart size={16} className={saved ? 'fill-neg text-neg' : ''} />{withText && (saved ? 'Saved' : 'Save')}
    </button>
  )
}

export function ProductCard({ product }: { product: ProductCardData }) {
  const s = product.stats
  return (
    <article className="flex flex-col overflow-hidden rounded-xl border border-line bg-white transition-shadow hover:shadow-lg">
      <div className="relative">
        <Link to={`/product/${product.id}`} tabIndex={-1} aria-hidden><ProductImage product={product} className="h-40 w-full" iconSize={52} /></Link>
        <div className="absolute right-2 top-2"><SaveButton id={product.id} /></div>
        {product.is_synthetic && <div className="absolute bottom-2 left-2"><SampleTag /></div>}
      </div>
      <div className="flex flex-1 flex-col gap-2 p-4">
        <p className="text-sm text-muted">{product.brand || 'Brand unknown'}</p>
        <h3 className="line-clamp-2 min-h-[2.6em] leading-snug"><Link to={`/product/${product.id}`} className="hover:text-brand">{product.name}</Link></h3>
        <p className="font-display text-xl font-bold">{money(product.price, product.currency)}</p>
        <p className="flex flex-wrap items-center gap-x-2 text-sm">
          <Stars value={s.average_rating ? Math.round(s.average_rating) : null} />
          {s.average_rating && <b>{s.average_rating}</b>}<span className="text-muted">{s.total} {s.total === 1 ? 'review' : 'reviews'}</span>
        </p>
        <SentimentBar stats={s} legend={false} />
        <p className="text-sm text-muted">{s.total ? <><b className="text-pos">{s.percent.positive}% positive</b> ({s.positive} of {s.total})</> : 'No sentiment yet'}</p>
        <Link to={`/product/${product.id}`} className="btn mt-auto">View product</Link>
      </div>
    </article>
  )
}

export const ProductGrid = ({ items }: { items: ProductCardData[] }) => (
  <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">{items.map((p) => <ProductCard key={p.id} product={p} />)}</div>
)
