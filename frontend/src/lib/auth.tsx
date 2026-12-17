import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { api, token } from './api'
import type { User } from './types'

interface Auth {
  user: User | null
  ready: boolean
  signIn: (path: 'login' | 'register', body: object) => Promise<User>
  signOut: () => void
}

const Context = createContext<Auth>(null!)
export const useAuth = () => useContext(Context)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [ready, setReady] = useState(!token.get())

  useEffect(() => {
    if (!token.get()) return
    api.get<User>('/auth/me').then(setUser).catch(() => token.set(null)).finally(() => setReady(true))
  }, [])

  const signIn: Auth['signIn'] = async (path, body) => {
    const res = await api.send<{ token: string; user: User }>(`/auth/${path}`, body)
    token.set(res.token)
    setUser(res.user)
    return res.user
  }
  const signOut = () => { token.set(null); setUser(null) }

  return <Context.Provider value={{ user, ready, signIn, signOut }}>{children}</Context.Provider>
}
