import { useEffect, useState, type FormEvent } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { ErrorNote } from '../components/ui'
import { api, useData } from '../lib/api'
import { useAuth } from '../lib/auth'

interface Draft {
  url: string; name: string; brand: string; category: string; description: string; price: number | string | null
  currency: string; image_url: string; variants: string[]; specs: { name: string; value: string }[]
  method: string; message?: string; existing_id?: number | null
}

const blank: Draft = { url: '', name: '', brand: '', category: 'Other', description: '', price: '', currency: 'INR', image_url: '', variants: [], specs: [], method: 'manual' }

export default function AddProduct() {
  const { user } = useAuth()
  const go = useNavigate()
  const [params] = useSearchParams()
  const [url, setUrl] = useState(params.get('url') ?? '')
  const [draft, setDraft] = useState<Draft | null>(null)
  const [specText, setSpecText] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const categories = useData<{ categories: string[] }>('/meta').data?.categories ?? []
  const set = (patch: Partial<Draft>) => setDraft((d) => ({ ...d!, ...patch }))

  const show = (d: Draft) => { setDraft(d); setSpecText(d.specs.map((s) => `${s.name}: ${s.value}`).join('\n')) }

  const analyse = async (link: string) => {
    setBusy(true)
    setError('')
    try { show(await api.send<Draft>('/products/preview', { url: link })) } catch (e) { setError((e as Error).message) }
    setBusy(false)
  }

  useEffect(() => { if (user && params.get('url')) analyse(params.get('url')!) }, []) // eslint-disable-line

  if (!user) return <p><Link className="link" to="/login">Sign in</Link> to add a product.</p>

  const save = async (e: FormEvent) => {
    e.preventDefault()
    setError('')
    const d = draft!
    const specs = specText.split('\n').map((line) => line.split(/:(.*)/s)).filter((p) => p[0]?.trim() && p[1]?.trim())
      .map(([name, value]) => ({ name: name.trim(), value: value.trim() }))
    try {
      const { message, existing_id, ...body } = d
      const res = await api.send<{ id: number }>('/products', { ...body, specs, price: d.price === '' || d.price == null ? null : Number(d.price) })
      go(`/product/${res.id}`)
    } catch (err) {
      setError((err as Error).message)
    }
  }

  return (
    <div className="mx-auto max-w-2xl space-y-5">
      <h1>Add a product</h1>
      <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); analyse(url) }}>
        <input type="url" required className="field" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="Paste a product link to analyse it" aria-label="Product link" />
        <button className="btn" disabled={busy}>{busy ? 'Reading…' : 'Analyse'}</button>
      </form>
      {!draft && <button className="link text-sm" onClick={() => show(blank)}>I do not have a link, I will type the details</button>}
      <ErrorNote message={error} />
      {draft?.existing_id && <p className="rounded-md bg-wash p-3 text-sm">This link is already listed. <Link className="link" to={`/product/${draft.existing_id}`}>Open the product</Link></p>}
      {draft && !draft.existing_id && (
        <form onSubmit={save} className="panel grid gap-4 sm:grid-cols-2">
          {draft.message && <p className="rounded-md bg-wash p-3 text-sm sm:col-span-2">{draft.message}</p>}
          <label className="sm:col-span-2"><span className="label">Product name</span><input className="field" required minLength={2} value={draft.name} onChange={(e) => set({ name: e.target.value })} /></label>
          <label><span className="label">Brand</span><input className="field" value={draft.brand} onChange={(e) => set({ brand: e.target.value })} /></label>
          <label><span className="label">Category</span><select className="field" value={draft.category} onChange={(e) => set({ category: e.target.value })}>{categories.map((c) => <option key={c}>{c}</option>)}</select></label>
          <label><span className="label">Price ({draft.currency})</span><input className="field" type="number" min={0} step="0.01" value={draft.price ?? ''} onChange={(e) => set({ price: e.target.value })} /></label>
          <label><span className="label">Image link</span><input className="field" value={draft.image_url} onChange={(e) => set({ image_url: e.target.value })} /></label>
          <label className="sm:col-span-2"><span className="label">Description</span><textarea className="field" rows={3} value={draft.description} onChange={(e) => set({ description: e.target.value })} /></label>
          <label className="sm:col-span-2"><span className="label">Specifications, one per line as Name: value</span><textarea className="field" rows={4} value={specText} onChange={(e) => setSpecText(e.target.value)} placeholder={'Ingredients: Niacinamide, Zinc\nVolume: 30 ml'} /></label>
          {draft.variants.length > 0 && <p className="text-sm sm:col-span-2"><b>Variants found:</b> {draft.variants.join(', ')}</p>}
          <button className="btn sm:col-span-2">Save product</button>
        </form>
      )}
    </div>
  )
}
