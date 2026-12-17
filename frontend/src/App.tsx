import { lazy, Suspense } from 'react'
import { Link, NavLink, Navigate, Outlet, Route, Routes } from 'react-router-dom'
import { Loading } from './components/ui'
import { useAuth } from './lib/auth'
import AddProduct from './pages/AddProduct'
import Compare from './pages/Compare'
import Home from './pages/Home'
import { Explore, Login, MyReviews } from './pages/Other'
import Product from './pages/Product'

const Admin = lazy(() => import('./pages/admin/Admin'))

function Shop() {
  const { user, signOut } = useAuth()
  const link = ({ isActive }: { isActive: boolean }) => `text-sm font-medium ${isActive ? 'text-brand' : 'text-ink hover:text-brand'}`
  return (
    <>
      <header className="border-b border-line">
        <nav className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3">
          <Link to="/" className="mr-auto font-display text-xl font-extrabold">REVIEW<span className="text-brand">INTEL</span></Link>
          <NavLink to="/explore" className={link}>Browse products</NavLink>
          <NavLink to="/add" className={link}>Add a product</NavLink>
          <NavLink to="/compare" className={link}>Compare</NavLink>
          {user && <NavLink to="/mine" className={link}>My reviews</NavLink>}
          {user?.role === 'admin' && <NavLink to="/admin" className={link}>Admin</NavLink>}
          {user ? <button className="btn-plain" onClick={signOut}>Sign out</button> : <Link to="/login" className="btn">Sign in</Link>}
        </nav>
      </header>
      <main className="mx-auto max-w-6xl px-4 py-8"><Outlet /></main>
      <footer className="border-t border-line px-4 py-6 text-center text-sm text-muted">Real experiences. Intelligent reviews. Smarter decisions.</footer>
    </>
  )
}

export default function App() {
  const { user, ready } = useAuth()
  if (!ready) return <Loading />
  return (
    <Suspense fallback={<Loading />}>
      <Routes>
        <Route element={<Shop />}>
          <Route index element={<Home />} />
          <Route path="explore" element={<Explore />} />
          <Route path="add" element={<AddProduct />} />
          <Route path="product/:id" element={<Product />} />
          <Route path="compare" element={<Compare />} />
          <Route path="mine" element={user ? <MyReviews /> : <Navigate to="/login" />} />
          <Route path="login" element={<Login />} />
          <Route path="*" element={<p>That page does not exist. <Link className="link" to="/">Go home</Link></p>} />
        </Route>
        {/* The server enforces this too; the redirect is only for convenience. */}
        <Route path="admin/*" element={user?.role === 'admin' ? <Admin /> : <Navigate to="/login" />} />
      </Routes>
    </Suspense>
  )
}
