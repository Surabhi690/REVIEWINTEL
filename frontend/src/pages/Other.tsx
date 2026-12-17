import { useState, type FormEvent } from 'react'
import { Navigate, useSearchParams } from 'react-router-dom'
import { Empty, ErrorNote, Loading, ProductGrid } from '../components/ui'
import { useData } from '../lib/api'
import { useAuth } from '../lib/auth'
import type { ProductCard } from '../lib/types'
import { SearchForm } from './Home'

export function Explore() {
  const [params] = useSearchParams()
  const q = params.get('q') ?? ''
  const category = params.get('category') ?? ''
  const meta = useData<{ categories: string[] }>('/meta').data
  const { data, error } = useData<ProductCard[]>(`/products?${new URLSearchParams({ q, category })}`)
  return (
    <div className="space-y-5">
      <h1>{category || 'Browse products'}</h1>
      {meta && <SearchForm key={q + category} categories={meta.categories} initial={{ q, category }} />}
      {!data ? <Loading error={error} /> : data.length ? (
        <>
          <p className="text-sm text-muted">{data.length} {data.length === 1 ? 'product' : 'products'}</p>
          <ProductGrid items={data} />
        </>
      ) : <Empty>Nothing matches. Try fewer words, or add the product from its link.</Empty>}
    </div>
  )
}

export function Login() {
  const { user, signIn } = useAuth()
  const [params, setParams] = useSearchParams()
  const register = params.get('mode') === 'register'
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  // Only follow addresses inside this site.
  const next = params.get('next') ?? ''
  if (user) return <Navigate to={next.startsWith('/') && !next.startsWith('//') ? next : user.role === 'admin' ? '/admin' : '/'} replace />

  const submit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      await signIn(register ? 'register' : 'login', Object.fromEntries(new FormData(e.currentTarget)))
    } catch (err) {
      setError((err as Error).message)
      setBusy(false)
    }
  }
  const switchMode = () => { setError(''); setParams({ ...(register ? {} : { mode: 'register' }), ...(next ? { next } : {}) }) }
  return (
    <div className="panel mx-auto max-w-sm space-y-4 !p-7">
      <h1>{register ? 'Create an account' : 'Sign in'}</h1>
      <form onSubmit={submit} className="space-y-3">
        {register && <label className="block"><span className="label">Name</span><input name="name" className="field" required minLength={2} autoComplete="name" /></label>}
        <label className="block"><span className="label">Email</span><input name="email" type="email" className="field" required autoComplete="email" /></label>
        <label className="block"><span className="label">Password</span><input name="password" type="password" className="field" required minLength={8} autoComplete={register ? 'new-password' : 'current-password'} /></label>
        <ErrorNote message={error} />
        <button className="btn w-full" disabled={busy}>{register ? 'Create account' : 'Sign in'}</button>
      </form>
      <button className="link text-sm" onClick={switchMode}>{register ? 'I already have an account' : 'Create a new account'}</button>
      {!register && <p className="text-sm text-muted">Demo accounts are listed in backend/.env.example.</p>}
    </div>
  )
}
