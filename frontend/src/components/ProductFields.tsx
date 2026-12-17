import { Plus, Trash2 } from 'lucide-react'
import { useData } from '../lib/api'

export interface Draft {
  url: string; name: string; brand: string; category: string; description: string; price: number | string | null
  currency: string; image_url: string; variants: string[]; specs: { name: string; value: string }[]
  method: string; message?: string; existing_id?: number | null; domain?: string
}

/** The body the product endpoints expect: blank spec rows dropped, price as a number. */
export function productBody(d: Draft) {
  const { message, existing_id, domain, ...rest } = d
  return {
    ...rest,
    price: d.price === '' || d.price == null ? null : Number(d.price),
    specs: d.specs.map((s) => ({ name: s.name.trim(), value: s.value.trim() })).filter((s) => s.name && s.value),
  }
}

export default function ProductFields({ draft, onChange }: { draft: Draft; onChange: (patch: Partial<Draft>) => void }) {
  const categories = useData<{ categories: string[] }>('/meta').data?.categories ?? [draft.category]
  const spec = (i: number, patch: object) => onChange({ specs: draft.specs.map((s, n) => (n === i ? { ...s, ...patch } : s)) })
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <label className="sm:col-span-2"><span className="label">Product name</span><input className="field" required minLength={2} maxLength={300} value={draft.name} onChange={(e) => onChange({ name: e.target.value })} /></label>
      <label><span className="label">Brand</span><input className="field" maxLength={120} value={draft.brand} onChange={(e) => onChange({ brand: e.target.value })} /></label>
      <label><span className="label">Category</span><select className="field" value={draft.category} onChange={(e) => onChange({ category: e.target.value })}>{categories.map((c) => <option key={c}>{c}</option>)}</select></label>
      <label><span className="label">Price ({draft.currency})</span><input className="field" type="number" min={0} step="0.01" value={draft.price ?? ''} onChange={(e) => onChange({ price: e.target.value })} /></label>
      <label><span className="label">Image link</span><input className="field" type="url" maxLength={1000} value={draft.image_url} onChange={(e) => onChange({ image_url: e.target.value })} placeholder="https://" /></label>
      <label className="sm:col-span-2"><span className="label">Description</span><textarea className="field" rows={3} maxLength={5000} value={draft.description} onChange={(e) => onChange({ description: e.target.value })} /></label>
      <fieldset className="space-y-2 sm:col-span-2">
        <legend className="label">Specifications</legend>
        {draft.specs.map((s, i) => (
          <div key={i} className="flex gap-2">
            <input className="field !w-2/5" maxLength={120} value={s.name} onChange={(e) => spec(i, { name: e.target.value })} placeholder="Name" aria-label={`Specification ${i + 1} name`} />
            <input className="field" maxLength={600} value={s.value} onChange={(e) => spec(i, { value: e.target.value })} placeholder="Value" aria-label={`Specification ${i + 1} value`} />
            <button type="button" className="btn-plain" aria-label={`Remove specification ${i + 1}`} onClick={() => onChange({ specs: draft.specs.filter((_, n) => n !== i) })}><Trash2 size={14} /></button>
          </div>
        ))}
        {draft.specs.length < 40 && <button type="button" className="btn-plain" onClick={() => onChange({ specs: [...draft.specs, { name: '', value: '' }] })}><Plus size={14} />Add specification</button>}
      </fieldset>
      {draft.variants.length > 0 && <p className="text-sm sm:col-span-2"><b>Variants found:</b> {draft.variants.join(', ')}</p>}
    </div>
  )
}
