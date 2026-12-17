import { ChevronDown, Heart, LayoutDashboard, LogOut, Settings, Star, User as UserIcon, type LucideIcon } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { day } from '../lib/format'
import { Avatar } from './ui'

export default function AccountMenu() {
  const { user, signOut, refresh } = useAuth()
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  const { pathname, search } = useLocation()
  const go = useNavigate()

  useEffect(() => setOpen(false), [pathname, search])
  useEffect(() => {
    if (!open) return
    const close = (e: Event) => {
      if (e instanceof KeyboardEvent ? e.key === 'Escape' : !box.current?.contains(e.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', close)
    document.addEventListener('keydown', close)
    return () => { document.removeEventListener('mousedown', close); document.removeEventListener('keydown', close) }
  }, [open])

  if (!user) return null
  const unread = user.notifications?.filter((n) => !n.read) ?? []
  const links: [string, string, LucideIcon][] = user.role === 'admin'
    ? [['/admin', 'Admin dashboard', LayoutDashboard], ['/admin/profile', 'Admin profile', UserIcon]]
    : [['/profile', 'My profile', UserIcon], ['/mine', 'My reviews', Star], ['/profile?tab=saved', 'Saved products', Heart], ['/profile?tab=settings', 'Account settings', Settings]]

  const toggle = () => {
    if (open && unread.length) api.send('/profile/notifications/read').then(refresh)
    setOpen(!open)
  }

  return (
    <div ref={box} className="relative">
      <button className="flex cursor-pointer items-center gap-2 rounded-full border border-line py-1 pl-1 pr-2 hover:border-ink" onClick={toggle} aria-expanded={open} aria-haspopup="true">
        <span className="relative"><Avatar person={user} size={30} />{unread.length > 0 && <i className="absolute -right-0.5 -top-0.5 h-2.5 w-2.5 rounded-full border-2 border-white bg-neg" aria-label="New notifications" />}</span>
        <span className="max-w-32 truncate text-sm font-medium">{user.name}</span>
        <ChevronDown size={14} />
      </button>
      {open && (
        <div className="absolute right-0 z-50 mt-2 w-64 rounded-xl border border-line bg-white p-2 shadow-xl">
          <div className="border-b border-line px-3 pb-2 pt-1">
            <p className="truncate font-semibold">{user.name}</p>
            <p className="truncate text-sm text-muted">{user.email}</p>
            {user.role === 'admin' && <p className="text-xs font-semibold text-brand">Administrator</p>}
          </div>
          {unread.slice(0, 3).map((n) => <p key={n.id} className="border-b border-line px-3 py-2 text-sm">{n.message} <span className="text-muted">{day(n.at)}</span></p>)}
          {links.map(([to, name, Icon]) => <Link key={to} to={to} className="flex items-center gap-3 rounded-md px-3 py-2 text-sm hover:bg-wash"><Icon size={16} />{name}</Link>)}
          <button onClick={() => { go('/'); signOut() }} className="flex w-full cursor-pointer items-center gap-3 rounded-md border-t border-line px-3 py-2 text-sm hover:bg-wash"><LogOut size={16} />Sign out</button>
        </div>
      )}
    </div>
  )
}
