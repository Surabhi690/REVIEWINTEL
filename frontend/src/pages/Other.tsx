import { useState, type FormEvent } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import ReviewCard from '../components/ReviewCard'
import ReviewForm from '../components/ReviewForm'
import { Empty, ErrorNote, Loading, ProductRow } from '../components/ui'
import { api, useData } from '../lib/api'
import { useAuth } from '../lib/auth'
import type { ProductCard, Review, User } from '../lib/types'
import { SearchForm } from './Home'

export function Explore() {
  const [params] = useSearchParams()
  const q = params.get('q') ?? ''
  const category = params.get('category') ?? ''
  const meta = useData<{ categories: string[] }>('/meta').data
  const { data, error } = useData<ProductCard[]>(`/products?${new URLSearchParams({ q, category })}`)
  return (
    <div className="space-y-5">
      <h1>Browse products</h1>
      {meta && <SearchForm key={q + category} categories={meta.categories} initial={{ q, category }} />}
      {!data ? <Loading error={error} /> : data.length ? (
        <div className="grid gap-x-8 md:grid-cols-2">{data.map((p) => <ProductRow key={p.id} product={p} />)}</div>
      ) : <Empty>Nothing matches. Try fewer words, or add the product from its link.</Empty>}
    </div>
  )
}

export function Login() {
  const { signIn } = useAuth()
  const go = useNavigate()
  const [register, setRegister] = useState(false)
  const [error, setError] = useState('')
  const submit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    setError('')
    try {
      const user = await signIn(register ? 'register' : 'login', Object.fromEntries(new FormData(e.currentTarget)))
      go(user.role === 'admin' ? '/admin' : '/')
    } catch (err) {
      setError((err as Error).message)
    }
  }
  return (
    <div className="mx-auto max-w-sm space-y-4">
      <h1>{register ? 'Create an account' : 'Sign in'}</h1>
      <form onSubmit={submit} className="space-y-3">
        {register && <label className="block"><span className="label">Name</span><input name="name" className="field" required minLength={2} autoComplete="name" /></label>}
        <label className="block"><span className="label">Email</span><input name="email" type="email" className="field" required autoComplete="email" /></label>
        <label className="block"><span className="label">Password</span><input name="password" type="password" className="field" required minLength={8} autoComplete={register ? 'new-password' : 'current-password'} /></label>
        <ErrorNote message={error} />
        <button className="btn w-full">{register ? 'Create account' : 'Sign in'}</button>
      </form>
      <button className="link text-sm" onClick={() => setRegister(!register)}>{register ? 'I already have an account' : 'Create a new account'}</button>
      {!register && <p className="text-sm text-muted">Demo accounts are listed in backend/.env.example.</p>}
    </div>
  )
}

export function MyReviews() {
  const { data, error, reload } = useData<Review[]>('/me/reviews')
  const me = useData<User>('/auth/me')
  const meta = useData<{ categories: string[] }>('/meta').data
  const [editing, setEditing] = useState<Review | null>(null)
  if (!data) return <Loading error={error} />
  const followed = me.data?.categories ?? []
  const toggle = async (c: string) => {
    await api.send('/auth/preferences', { categories: followed.includes(c) ? followed.filter((x) => x !== c) : [...followed, c] }, 'PUT')
    window.location.reload()
  }
  return (
    <div className="space-y-6">
      <h1>My reviews</h1>
      {!!me.data?.notifications?.length && <ul className="rounded-lg bg-wash p-4 text-sm">{me.data.notifications.map((n) => <li key={n.id}>{n.message}</li>)}</ul>}
      <fieldset>
        <legend className="label">Categories to show first on your home page</legend>
        <div className="flex flex-wrap gap-2">
          {meta?.categories.map((c) => <button key={c} aria-pressed={followed.includes(c)} onClick={() => toggle(c)} className={followed.includes(c) ? 'btn' : 'btn-plain'}>{c}</button>)}
        </div>
      </fieldset>
      {editing && (
        <section className="panel">
          <h2 className="mb-3">Edit your review of {editing.product_name}</h2>
          <ReviewForm productId={editing.product_id} initial={editing} onSaved={reload} />
          <button className="link mt-3 text-sm" onClick={() => setEditing(null)}>Close</button>
        </section>
      )}
      {data.length === 0 ? <Empty>You have not written a review yet. Open a product to write your first.</Empty> : data.map((r) => (
        <div key={`${r.id}-${r.status}-${r.body}`}>
          <ReviewCard review={r} showProduct onEdit={setEditing} />
          <button className="text-sm text-neg underline" onClick={async () => { if (window.confirm('Delete this review? This cannot be undone.')) { await api.send(`/reviews/${r.id}`, undefined, 'DELETE'); reload() } }}>Delete review</button>
        </div>
      ))}
    </div>
  )
}
