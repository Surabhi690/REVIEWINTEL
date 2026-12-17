import { Boxes, ClipboardCheck, Download, Grid3x3, History, LayoutDashboard, Lightbulb, LogOut, PanelLeft, Smile, Store } from 'lucide-react'
import { useState } from 'react'
import { Link, NavLink, Route, Routes, useLocation } from 'react-router-dom'
import { Avatar } from '../../components/ui'
import { useData } from '../../lib/api'
import { useAuth } from '../../lib/auth'
import Profile from '../Profile'
import EditProduct from './EditProduct'
import { Aspects, Intelligence } from './Insights'
import { Overview, ProductAnalytics, Products, Sentiment, Timeline } from './Analytics'
import { Moderation, Reports } from './Manage'

const PAGES = [
  ['', 'Overview', LayoutDashboard], ['sentiment', 'Sentiment monitor', Smile], ['timeline', 'Review timeline', History],
  ['products', 'Products', Boxes], ['aspects', 'Aspects', Grid3x3], ['intelligence', 'AI intelligence', Lightbulb],
  ['reviews', 'Reviews and moderation', ClipboardCheck], ['reports', 'Reports and settings', Download],
] as const

export default function Admin() {
  const [wide, setWide] = useState(() => window.innerWidth > 900)
  const { user, signOut } = useAuth()
  const { pathname } = useLocation()
  const attention = useData<{ statuses: { pending: number }; synthetic: number }>(`/admin/attention?at=${encodeURIComponent(pathname)}`).data
  const item = ({ isActive }: { isActive: boolean }) => `flex items-center gap-3 rounded-md px-3 py-2 text-sm ${isActive ? 'bg-white/15 text-white' : 'text-white/70 hover:text-white'}`
  return (
    <div className="flex min-h-screen bg-wash">
      <aside className={`sticky top-0 flex h-screen shrink-0 flex-col gap-1 bg-ink p-2 ${wide ? 'w-60' : 'w-14'}`}>
        <button className="flex cursor-pointer items-center gap-3 px-3 py-3 text-white" onClick={() => setWide(!wide)} aria-label="Collapse or expand menu">
          <PanelLeft size={18} />{wide && <span className="font-display font-bold">REVIEWINTEL</span>}
        </button>
        {PAGES.map(([to, name, Icon]) => (
          <NavLink key={to} to={`/admin/${to}`} end={!to} className={item} title={name}>
            <Icon size={18} className="shrink-0" />{wide && name}
            {wide && to === 'reviews' && !!attention?.statuses.pending && <span className="ml-auto rounded-full bg-mix px-1.5 text-xs font-bold text-ink" aria-label={`${attention.statuses.pending} pending`}>{attention.statuses.pending}</span>}
          </NavLink>
        ))}
        <NavLink to="/" className={`${item({ isActive: false })} mt-auto`} title="Customer site"><Store size={18} />{wide && 'Customer site'}</NavLink>
        {user && (
          <Link to="/admin/profile" className="flex items-center gap-2 rounded-md border-t border-white/15 px-1.5 py-2 text-white hover:bg-white/10" title="Admin profile">
            <Avatar person={user} size={28} />{wide && <span className="min-w-0"><span className="block truncate text-sm font-semibold">{user.name}</span><span className="block text-xs text-white/60">Administrator</span></span>}
          </Link>
        )}
        <button className={`${item({ isActive: false })} cursor-pointer`} onClick={signOut} title="Sign out"><LogOut size={18} className="shrink-0" />{wide && 'Sign out'}</button>
      </aside>
      <main className="min-w-0 flex-1 p-4 md:p-8">
        {!!attention?.synthetic && (
          <p className="mb-4 rounded-md border border-mix/50 bg-mix/10 px-3 py-2 text-sm">
            Charts, insights and lists here include {attention.synthetic} synthetic sample reviews, made up for demonstration.
          </p>
        )}
        <Routes>
          <Route index element={<Overview />} />
          <Route path="sentiment" element={<Sentiment />} />
          <Route path="timeline" element={<Timeline />} />
          <Route path="products" element={<Products />} />
          <Route path="products/:id" element={<ProductAnalytics />} />
          <Route path="products/:id/edit" element={<EditProduct />} />
          <Route path="profile" element={<Profile />} />
          <Route path="aspects" element={<Aspects />} />
          <Route path="intelligence" element={<Intelligence />} />
          <Route path="reviews" element={<Moderation />} />
          <Route path="reports" element={<Reports />} />
        </Routes>
      </main>
    </div>
  )
}
