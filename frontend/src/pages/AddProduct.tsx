import { Check, LoaderCircle, Minus } from 'lucide-react'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import ProductFields, { productBody, type Draft } from '../components/ProductFields'
import { ErrorNote, ProductImage } from '../components/ui'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { money } from '../lib/format'

const blank: Draft = { url: '', name: '', brand: '', category: 'Other', description: '', price: '', currency: 'INR', image_url: '', variants: [], specs: [], method: 'manual' }
const STEPS = ['Paste link', 'Identify product', 'Check details', 'Save']

function Steps({ current }: { current: number }) {
  return (
    <ol className="flex gap-2">
      {STEPS.map((name, i) => (
        <li key={name} aria-current={i === current ? 'step' : undefined} className={`flex-1 border-t-4 pt-2 text-xs font-semibold sm:text-sm ${i <= current ? 'border-brand text-ink' : 'border-line text-muted'}`}>
          {i + 1}. {name}
        </li>
      ))}
    </ol>
  )
}

/** What the page really gave us, field by field. Taken before the user edits anything. */
function Status({ found }: { found: Draft }) {
  const read = found.method === 'page-metadata'
  const rows: [string, boolean, string?][] = [
    ['Name', !!found.name, read ? undefined : 'guessed from the link'], ['Brand', !!found.brand], ['Price', found.price != null && found.price !== ''],
    ['Image', !!found.image_url], ['Description', !!found.description], ['Specifications', found.specs.length > 0],
  ]
  return (
    <section className={`rounded-xl border p-4 ${read ? 'border-pos/40 bg-pos/5' : 'border-mix/50 bg-mix/10'}`} role="status">
      <h2 className="!text-lg">{read ? 'Product identified from the page' : 'The page was not read'}</h2>
      <p className="mt-1 text-sm">{found.message}</p>
      <ul className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-sm">
        {rows.map(([name, ok, note]) => (
          <li key={name} className={`flex items-center gap-1 ${ok ? '' : 'text-muted'}`}>
            {ok ? <Check size={14} className="text-pos" /> : <Minus size={14} />}{name}: {ok ? note ?? 'found' : 'not found'}
          </li>
        ))}
      </ul>
    </section>
  )
}

function Preview({ draft }: { draft: Draft }) {
  const specs = draft.specs.filter((s) => s.name && s.value)
  return (
    <aside className="overflow-hidden rounded-xl border border-line bg-white lg:sticky lg:top-20">
      <ProductImage product={{ name: draft.name || 'Product', image_url: draft.image_url, category: draft.category }} className="h-52 w-full" iconSize={64} />
      <div className="space-y-2 p-4">
        <p className="text-sm text-muted">{draft.brand || 'Brand not given'}, {draft.category}</p>
        <h3 className="break-words">{draft.name || 'Product name'}</h3>
        <p className="font-display text-xl font-bold">{money(draft.price === '' || draft.price == null ? null : Number(draft.price), draft.currency)}</p>
        <p className="line-clamp-4 text-sm">{draft.description || <span className="text-muted">No description.</span>}</p>
        {specs.length > 0 && <table><tbody>{specs.slice(0, 6).map((s, i) => <tr key={i}><th>{s.name}</th><td className="break-all">{s.value}</td></tr>)}</tbody></table>}
        {draft.url && <a className="link block break-all text-sm" href={draft.url} target="_blank" rel="noreferrer">Original listing</a>}
      </div>
    </aside>
  )
}

export default function AddProduct() {
  const { user } = useAuth()
  const go = useNavigate()
  const [params] = useSearchParams()
  const [url, setUrl] = useState(params.get('url') ?? '')
  const [draft, setDraft] = useState<Draft | null>(null)
  const [found, setFound] = useState<Draft | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState<'' | 'reading' | 'saving'>('')
  const started = useRef(false)

  const analyse = async (link: string) => {
    setBusy('reading'); setError(''); setDraft(null); setFound(null)
    try {
      const result = await api.send<Draft>('/products/preview', { url: link })
      setDraft(result); setFound(result)
    } catch (e) { setError((e as Error).message) }
    setBusy('')
  }

  useEffect(() => {
    const link = params.get('url')
    if (user && link && !started.current) { started.current = true; analyse(link) }
  }, [user]) // eslint-disable-line

  if (!user) return <p><Link className="link" to={`/login?next=${encodeURIComponent(`/add?${params}`)}`}>Sign in</Link> to add a product.</p>

  const save = async (e: FormEvent) => {
    e.preventDefault()
    setBusy('saving'); setError('')
    try {
      const res = await api.send<{ id: number }>('/products', productBody(draft!))
      go(`/product/${res.id}`)
    } catch (err) { setError((err as Error).message); setBusy('') }
  }

  const exists = draft?.existing_id
  const step = busy === 'saving' ? 3 : busy === 'reading' ? 1 : draft && !exists ? 2 : 0

  return (
    <div className="mx-auto max-w-5xl space-y-5">
      <h1>Add a product</h1>
      <Steps current={step} />
      <form className="panel flex flex-col gap-2 sm:flex-row" onSubmit={(e) => { e.preventDefault(); analyse(url) }}>
        <input type="url" required className="field" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="Paste a product link to analyse it" aria-label="Product link" />
        <button className="btn" disabled={!!busy}>Analyse</button>
      </form>
      {!draft && !busy && <button className="link text-sm" onClick={() => { setFound(null); setDraft(blank) }}>I do not have a link, I will type the details</button>}
      {busy === 'reading' && <p className="flex items-center gap-2 text-sm" role="status"><LoaderCircle size={18} className="animate-spin text-brand" />Checking the link and looking for published product details. This can take a few seconds.</p>}
      <ErrorNote message={error} />
      {exists && <p className="rounded-md bg-wash p-3 text-sm">This link is already listed. <Link className="link" to={`/product/${exists}`}>Open the product</Link></p>}
      {draft && !exists && (
        <>
          {found && <Status found={found} />}
          <div className="grid items-start gap-5 lg:grid-cols-[1fr_20rem]">
            <form onSubmit={save} className="panel space-y-4">
              <h2>Check and complete the details</h2>
              <p className="text-sm text-muted">Leave anything you do not know empty.</p>
              <ProductFields draft={draft} onChange={(patch) => setDraft((d) => ({ ...d!, ...patch }))} />
              <button className="btn w-full" disabled={!!busy}>{busy === 'saving' ? 'Saving…' : 'Save product'}</button>
            </form>
            <Preview draft={draft} />
          </div>
        </>
      )}
    </div>
  )
}
