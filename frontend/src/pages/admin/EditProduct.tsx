import { useEffect, useState, type FormEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import ProductFields, { productBody, type Draft } from '../../components/ProductFields'
import { ErrorNote, Loading } from '../../components/ui'
import { api, useData } from '../../lib/api'
import type { Product } from '../../lib/types'

export default function EditProduct() {
  const { id } = useParams()
  const go = useNavigate()
  const { data, error } = useData<Product>(`/products/${id}`)
  const [draft, setDraft] = useState<Draft | null>(null)
  const [failed, setFailed] = useState('')
  useEffect(() => {
    if (data) setDraft({ url: '', method: 'manual', name: data.name, brand: data.brand, category: data.category, description: data.description,
      price: data.price, currency: data.currency, image_url: data.image_url, variants: data.variants, specs: data.specs.map(({ name, value }) => ({ name, value })) })
  }, [data])
  if (!draft) return <Loading error={error} />
  const save = async (e: FormEvent) => {
    e.preventDefault()
    try { await api.send(`/admin/products/${id}`, productBody(draft), 'PUT'); go('/admin/products') } catch (err) { setFailed((err as Error).message) }
  }
  return (
    <div className="max-w-3xl space-y-4">
      <h1>Edit product</h1>
      <form onSubmit={save} className="panel space-y-4">
        <ProductFields draft={draft} onChange={(patch) => setDraft((d) => ({ ...d!, ...patch }))} />
        <ErrorNote message={failed} />
        <div className="flex gap-2"><button className="btn">Save changes</button><Link className="btn-plain" to="/admin/products">Cancel</Link></div>
      </form>
    </div>
  )
}
