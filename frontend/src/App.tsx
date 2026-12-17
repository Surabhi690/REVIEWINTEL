import { Menu, X } from 'lucide-react'
import { lazy, Suspense, useEffect, useState } from 'react'
import { Link, NavLink, Navigate, Outlet, Route, Routes, useLocation } from 'react-router-dom'
import AccountMenu from './components/AccountMenu'
import { Loading } from './components/ui'
import { useAuth } from './lib/auth'
import AddProduct from './pages/AddProduct'
import Compare from './pages/Compare'
import Home from './pages/Home'
import MyReviews from './pages/MyReviews'
import { Explore, Login } from './pages/Other'
import Product from './pages/Product'
import Profile from './pages/Profile'

const Admin = lazy(() => import('./pages/admin/Admin'))

function Shop() {
  const { user } = useAuth()
  const [menu, setMenu] = useState(false)
  const { pathname, search } = useLocation()
  useEffect(() => { setMenu(false); window.scrollTo(0, 0) }, [pathname])
  useEffect(() => setMenu(false), [search])
  const links: [string, string][] = [['/explore', 'Browse products'], ['/add', 'Add a product'], ['/compare', 'Compare'],
    ...(user?.role === 'admin' ? [['/admin', 'Admin dashboard'] as [string, string]] : [])]
  const link = ({ isActive }: { isActive: boolean }) => `block py-1 text-sm font-medium ${isActive ? 'text-brand' : 'text-ink hover:text-brand'}`
  return (
    <div className="flex min-h-screen flex-col">
      <header className="sticky top-0 z-40 border-b border-line bg-white">
        <nav className="mx-auto flex max-w-6xl items-center gap-3 px-4 py-3 md:gap-7">
          <button className="cursor-pointer md:hidden" onClick={() => setMenu(!menu)} aria-label="Menu" aria-expanded={menu}>{menu ? <X size={22} /> : <Menu size={22} />}</button>
          <Link to="/" className="mr-auto font-display text-xl font-extrabold">REVIEW<span className="text-brand">INTEL</span></Link>
          <div className="hidden gap-7 md:flex">{links.map(([to, name]) => <NavLink key={to} to={to} className={link}>{name}</NavLink>)}</div>
          {user ? <AccountMenu /> : (
            <div className="flex items-center gap-2">
              <Link to="/login" className="btn-plain">Sign in</Link>
              <Link to="/login?mode=register" className="btn hidden sm:inline-flex">Create account</Link>
            </div>
          )}
        </nav>
        {menu && (
          <div className="border-t border-line px-4 py-2 md:hidden">
            {links.map(([to, name]) => <NavLink key={to} to={to} className={link}>{name}</NavLink>)}
            {!user && <NavLink to="/login?mode=register" className={link}>Create account</NavLink>}
          </div>
        )}
      </header>
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8"><Outlet /></main>
      <footer className="border-t border-line px-4 py-6 text-center text-sm text-muted">Real experiences. Intelligent reviews. Smarter decisions.</footer>
    </div>
  )
}

export default function App() {
  const { user, ready } = useAuth()
  const { pathname } = useLocation()
  if (!ready) return <Loading />
  const signedIn = (page: React.ReactNode) => (user ? page : <Navigate to={`/login?next=${encodeURIComponent(pathname)}`} />)
  return (
    <Suspense fallback={<Loading />}>
      <Routes>
        <Route element={<Shop />}>
          <Route index element={<Home />} />
          <Route path="explore" element={<Explore />} />
          <Route path="add" element={<AddProduct />} />
          <Route path="product/:id" element={<Product />} />
          <Route path="compare" element={<Compare />} />
          <Route path="mine" element={signedIn(<MyReviews />)} />
          <Route path="profile" element={signedIn(user?.role === 'admin' ? <Navigate to="/admin/profile" /> : <Profile />)} />
          <Route path="login" element={<Login />} />
          <Route path="*" element={<p>That page does not exist. <Link className="link" to="/">Go home</Link></p>} />
        </Route>
        {/* The server enforces this too; the redirect is only for convenience. */}
        <Route path="admin/*" element={user?.role === 'admin' ? <Admin /> : <Navigate to="/login" />} />
      </Routes>
    </Suspense>
  )
}
