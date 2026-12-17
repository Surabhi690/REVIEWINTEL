import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react'
import { api, token } from './api'
import type { User } from './types'

interface Auth {
  user: User | null
  ready: boolean
  signIn: (path: 'login' | 'register', body: object) => Promise<User>
  signOut: () => void
  refresh: () => Promise<User>
  toggleSaved: (productId: number) => Promise<void>
}

const Context = createContext<Auth>(null!)
export const useAuth = () => useContext(Context)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [ready, setReady] = useState(!token.get())

  const signOut = useCallback(() => { token.set(null); setUser(null) }, [])
  const refresh = useCallback(async () => {
    const fresh = await api.get<User>('/auth/me')
    setUser(fresh)
    return fresh
  }, [])

  useEffect(() => {
    window.addEventListener('session-ended', signOut)
    if (token.get()) refresh().catch(() => token.set(null)).finally(() => setReady(true))
    return () => window.removeEventListener('session-ended', signOut)
  }, [refresh, signOut])

  const signIn: Auth['signIn'] = async (path, body) => {
    const res = await api.send<{ token: string }>(`/auth/${path}`, body)
    token.set(res.token)
    return refresh()
  }

  const toggleSaved = async (id: number) => {
    const saved = user?.saved_ids?.includes(id)
    await api.send(`/products/${id}/save`, undefined, saved ? 'DELETE' : 'PUT')
    await refresh()
  }

  return <Context.Provider value={{ user, ready, signIn, signOut, refresh, toggleSaved }}>{children}</Context.Provider>
}
