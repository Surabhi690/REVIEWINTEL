import { useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { Counts, Trend } from '../components/charts'
import ReviewCard from '../components/ReviewCard'
import ReviewForm from '../components/ReviewForm'
import { Empty, ErrorNote, Loading, SampleTag, SaveButton, SentimentBar, Stars, StatusBadge, Thumb, TickStrip } from '../components/ui'
import { api, useData } from '../lib/api'
import { useAuth } from '../lib/auth'
import { ago, money } from '../lib/format'
import type { Brief, Point, Product as P, Review } from '../lib/types'

const NO_FILTER = { sentiment: '', rating: '', verified: '', source: '', aspect: '', sort: 'recent', ids: '' }

function Explorer({ product, filters, setFilters, version, onEdit }: {
  product: P; filters: typeof NO_FILTER; setFilters: (f: typeof NO_FILTER) => void; version: number; onEdit: (r: Review) => void
}) {
  const [page, setPage] = useState(1)
  const query = new URLSearchParams(Object.entries({ ...filters, page: String(page), v: String(version) }).filter(([, v]) => v))
  const { data, error } = useData<{ total: number; items: Review[] }>(`/products/${product.id}/reviews?${query}`)
  const select = (key: keyof typeof NO_FILTER, label: string, options: [string, string][]) => (
    <select className="field !w-auto" aria-label={label} value={filters[key]} onChange={(e) => { setPage(1); setFilters({ ...filters, ids: '', [key]: e.target.value }) }}>
      {options.map(([v, text]) => <option key={v} value={v}>{text}</option>)}
    </select>
  )
  return (
    <div>
      <div className="flex flex-wrap gap-2">
        {select('sentiment', 'Sentiment', [['', 'Any sentiment'], ['positive', 'Positive'], ['negative', 'Negative'], ['neutral', 'Neutral'], ['mixed', 'Mixed']])}
        {select('rating', 'Stars', [['', 'Any rating'], ...[5, 4, 3, 2, 1].map((n) => [String(n), `${n} star`] as [string, string])])}
        {select('aspect', 'Aspect', [['', 'Any aspect'], ...product.aspects.map((a) => [a.aspect, a.aspect] as [string, string])])}
        {select('source', 'Source', [['', 'All sources'], ['platform', 'Written here'], ['external', 'External']])}
        {select('verified', 'Verification', [['', 'Verified or not'], ['true', 'Verified purchases']])}
        {select('sort', 'Sort', [['recent', 'Most recent'], ['oldest', 'Oldest'], ['helpful', 'Most helpful']])}
        <button className="link text-sm" onClick={() => { setPage(1); setFilters(NO_FILTER) }}>Clear</button>
      </div>
      {filters.ids && <p className="mt-3 text-sm">Showing the reviews behind that point. <button className="link" onClick={() => setFilters(NO_FILTER)}>Show all</button></p>}
      {!data ? <Loading error={error} /> : (
        <>
          <p className="mt-3 text-sm text-muted">{data.total} reviews</p>
          {data.items.length === 0 && <Empty>No reviews match these filters.</Empty>}
          {data.items.map((r) => <ReviewCard key={`${r.id}-${version}`} review={r} onEdit={onEdit} />)}
          {data.total > 10 && (
            <div className="mt-4 flex items-center gap-3 text-sm">
              <button className="btn-plain" disabled={page === 1} onClick={() => setPage(page - 1)}>Previous</button>
              Page {page} of {Math.ceil(data.total / 10)}
              <button className="btn-plain" disabled={page * 10 >= data.total} onClick={() => setPage(page + 1)}>Next</button>
            </div>
          )}
        </>
      )}
    </div>
  )
}

const Recent = ({ name, items }: { name: string; items: Brief[] }) => (
  <div>
    <h3 className="mb-1">{name}</h3>
    {items.length === 0 && <p className="text-sm text-muted">None yet.</p>}
    {items.map((r) => (
      <blockquote key={r.id} className="border-b border-line py-2 text-sm">
        {r.body}<footer className="mt-1 flex gap-2 text-muted">{ago(r.date)}, {r.source} {r.is_synthetic && <SampleTag />}</footer>
      </blockquote>
    ))}
  </div>
)

/** Shows [#12] markers as buttons that open the review behind the sentence. */
function Cited({ text, onCite }: { text: string; onCite: (ids: number[]) => void }) {
  return <>{text.split(/(\[#\d+\])/).map((part, i) => {
    const m = part.match(/^\[#(\d+)\]$/)
    return m ? <button key={i} className="link text-sm" aria-label={`Open review ${m[1]}`} onClick={() => onCite([Number(m[1])])}>#{m[1]}</button> : part
  })}</>
}

function Ask({ id, onCite }: { id: number; onCite: (ids: number[]) => void }) {
  const [question, setQuestion] = useState('')
  const [reply, setReply] = useState<{ answer: string; reviews: number[]; written_by: string; note: string } | null>(null)
  const [error, setError] = useState('')
  return (
    <section className="panel">
      <h2 className="mb-2">Ask the reviews</h2>
      <form className="flex gap-2" onSubmit={async (e) => { e.preventDefault(); setError(''); try { setReply(await api.send(`/products/${id}/ask`, { question })) } catch (err) { setError((err as Error).message) } }}>
        <input className="field" required minLength={5} maxLength={300} value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="Does the battery drain quickly?" aria-label="Your question" />
        <button className="btn">Ask</button>
      </form>
      <ErrorNote message={error} />
      {reply && <div className="mt-3 text-sm" role="status">
        <p><Cited text={reply.answer} onCite={onCite} /> {reply.reviews.length > 0 && <button className="link" onClick={() => onCite(reply.reviews)}>Read these {reply.reviews.length} reviews</button>}</p>
        {reply.note && <p className="mt-1 text-muted">{reply.note}</p>}
      </div>}
    </section>
  )
}

function ProductView({ id }: { id: string }) {
  const { user } = useAuth()
  const { data: p, error, reload } = useData<P>(`/products/${id}`)
  const [filters, setFilters] = useState(NO_FILTER)
  const [version, setVersion] = useState(0)
  const [editing, setEditing] = useState<Review | null>(null)
  const [note, setNote] = useState('')
  const list = useRef<HTMLDivElement>(null)
  const form = useRef<HTMLDivElement>(null)
  const [mine, setMine] = useState<Review | null>(null)
  const [justSaved, setJustSaved] = useState(false)

  const counted = useRef('')
  useEffect(() => {
    // Once per visit, even though React runs effects twice in development.
    if (counted.current === id) return
    counted.current = id!
    api.send(`/products/${id}/viewed`).catch(() => {})
  }, [id])
  useEffect(() => {
    if (!user) return setMine(null)
    api.get<Review | null>(`/products/${id}/my-review`).then(setMine).catch(() => {})
  }, [id, user?.id, version])

  if (!p) return <Loading error={error} />
  const { stats: s, verdict: v } = p

  const cite = (ids: number[]) => { setFilters({ ...NO_FILTER, ids: ids.join(',') }); list.current?.scrollIntoView({ behavior: 'smooth' }) }
  const refresh = () => { setVersion((n) => n + 1); reload() }
  const points = (name: string, items: Point[], color: string) => (
    <div>
      <h3 className={color}>{name}</h3>
      {items.length === 0 && <p className="text-sm text-muted">Not enough repeated mentions yet.</p>}
      <ul>{items.map((x) => (
        <li key={x.aspect} className="flex justify-between border-b border-line py-1.5 text-sm">{x.aspect}
          <button className="link" onClick={() => cite(x.review_ids)}>{x.count} mentions</button></li>))}</ul>
    </div>
  )

  return (
    <div className="space-y-10">
      <header className="flex flex-col gap-5 sm:flex-row">
        <Thumb product={p} size={120} />
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-3"><h1>{p.name}</h1><SaveButton id={p.id} withText /></div>
          <p className="text-muted">{p.brand || 'Brand unknown'}, {p.category}, {money(p.price, p.currency)}</p>
          <p className="flex items-center gap-2 text-sm">
            <Stars value={s.average_rating ? Math.round(s.average_rating) : null} />
            {s.average_rating ? `${s.average_rating} average from ${s.rated} ratings` : 'Not rated yet'}, {s.total} reviews</p>
          {p.is_synthetic && <p className="text-sm"><SampleTag /> This product and its sample reviews are made up.</p>}
        </div>
      </header>

      <section className="panel">
        <h2>Product reality check</h2>
        <p className="mb-4 text-sm text-muted">{v.evidence}, {s.total} approved reviews ({s.total - s.external} written here, {s.external} external)</p>
        <TickStrip ticks={p.ticks} />
        <div className="mt-4"><SentimentBar stats={s} /></div>
      </section>

      <section>
        <h2>Understand before you buy</h2>
        <p className="mt-2 max-w-[68ch] text-lg"><Cited text={v.summary} onCite={cite} /></p>
        <p className="mt-1 text-sm text-muted">{v.note || `Summary ${v.written_by}.`}</p>
        <div className="mt-5 grid gap-8 md:grid-cols-2">
          {points('What customers love', v.loved, 'text-pos')}
          {points('What customers dislike', v.disliked, 'text-neg')}
        </div>
        {v.complaints?.written_by === 'language model' && (
          <div className="mt-5">
            <h3>Recurring complaints, found by a language model</h3>
            <ul>{v.complaints.items.map((c) => (
              <li key={c.theme} className="flex justify-between border-b border-line py-1.5 text-sm">{c.theme}
                <button className="link" onClick={() => cite(c.review_ids)}>{c.count} reviews</button></li>))}</ul>
            <p className="mt-1 text-sm text-muted">{v.complaints.note}</p>
          </div>
        )}
        {v.consider.length > 0 && <><h3 className="mt-5">Consider before buying</h3><ul className="list-disc pl-5 text-sm">{v.consider.map((c) => <li key={c}>{c}</li>)}</ul></>}
        {v.insufficient.length > 0 && <p className="mt-4 text-sm text-muted">Too little evidence to say anything about: {v.insufficient.join(', ')}.</p>}
      </section>

      <Ask id={p.id} onCite={cite} />

      <section>
        <h2 className="mb-3">What people really think</h2>
        <div className="grid gap-6 lg:grid-cols-2">
          <div><h3>Reviews by month</h3><Trend data={p.timeline} />{p.undated > 0 && <p className="text-sm text-muted">Reviews without a date, not plotted: {p.undated}.</p>}</div>
          <div><h3>Star ratings</h3><Counts data={p.ratings} x="rating" /></div>
          <Recent name="Recent positive experiences" items={p.recent_positive} />
          <Recent name="Recent negative experiences" items={p.recent_negative} />
        </div>
        {p.complaint_topics.length > 0 && <p className="mt-4 text-sm"><b>Themes in complaints:</b> {p.complaint_topics.map((t) => t.terms.slice(0, 2).join(', ')).join(' / ')}</p>}
      </section>

      <section className="grid gap-8 md:grid-cols-2">
        <div>
          <h2>About the product</h2>
          <p className="mt-2 text-sm">{p.description || 'No description available.'}</p>
          <p className="mt-2 text-sm text-muted">This is the seller's or submitter's description, not customer feedback.</p>
          {p.variants.length > 0 && <p className="mt-2 text-sm">Variants: {p.variants.join(', ')}</p>}
          {p.sources.map((src) => <p key={src.url} className="mt-2 text-sm"><a className="link" href={src.url} target="_blank" rel="noreferrer">Original listing on {src.domain}</a></p>)}
          {user && p.sources.length > 0 && <button className="btn-plain mt-3" onClick={async () => { try { setNote((await api.send<{ message: string }>(`/products/${p.id}/discover`)).message); refresh() } catch (e) { setNote((e as Error).message) } }}>Look for external reviews</button>}
          {note && <p className="mt-2 text-sm" role="status">{note}</p>}
        </div>
        <div>
          <h2>Specifications</h2>
          {p.specs.length === 0 ? <p className="mt-2 text-sm text-muted">No specifications available.</p> : (
            <table className="mt-2"><tbody>{p.specs.map((x) => <tr key={x.name}><th>{x.name}</th><td>{x.value}</td></tr>)}</tbody></table>
          )}
          <Link className="link mt-3 inline-block text-sm" to={`/compare?ids=${p.id}`}>Compare with another product</Link>
        </div>
      </section>

      <section ref={form} className="panel">
        <h2 className="mb-3">{editing ? 'Edit your review' : mine && !justSaved ? 'Your review' : 'Share your experience'}</h2>
        {mine && !editing && !justSaved ? (
          <div className="space-y-2">
            <p className="flex flex-wrap items-center gap-3 text-sm"><StatusBadge status={mine.status} /><Stars value={mine.rating} />You have already reviewed this product.</p>
            <p className="max-w-[70ch]">{mine.body}</p>
            <button className="btn-plain" onClick={() => setEditing(mine)}>Edit your review</button>
          </div>
        ) : (
          <ReviewForm key={editing?.id ?? 'new'} productId={p.id} initial={editing ?? undefined} onSaved={() => { setJustSaved(true); refresh() }} />
        )}
      </section>

      <section ref={list}>
        <h2 className="mb-3">All reviews</h2>
        <Explorer product={p} filters={filters} setFilters={setFilters} version={version}
          onEdit={(r) => { setJustSaved(false); setEditing(r); form.current?.scrollIntoView({ behavior: 'smooth' }) }} />
      </section>
    </div>
  )
}

/** A different product starts with fresh filters, forms and messages. */
export default function Product() {
  const { id } = useParams()
  return <ProductPage key={id} />
}

function ProductPage() {
  const { id } = useParams()
  return <ProductView key={id} id={id!} />
}
