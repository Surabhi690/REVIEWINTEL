import { useCallback, useEffect, useState } from 'react'

const KEY = 'reviewintel-token'
export const token = {
  get: () => localStorage.getItem(KEY),
  set: (value: string | null) => (value ? localStorage.setItem(KEY, value) : localStorage.removeItem(KEY)),
}

async function request(path: string, options: RequestInit = {}) {
  const headers = new Headers(options.headers)
  const current = token.get()
  if (current) headers.set('Authorization', `Bearer ${current}`)
  const res = await fetch(`/api${path}`, { ...options, headers }).catch(() => {
    throw new Error('Cannot reach the server. Is the backend running on port 8000?')
  })
  if (!res.ok) {
    const detail = await res.json().then((d) => d.detail).catch(() => null)
    const message = Array.isArray(detail)
      ? detail.map((d) => `${d.loc?.at(-1)}: ${d.msg}`).join('. ')
      : detail
    // An expired or replaced session: let the auth context sign out.
    if (res.status === 401 && current && path !== '/auth/login') window.dispatchEvent(new Event('session-ended'))
    throw new Error(message || `Request failed (${res.status})`)
  }
  return res
}

export const api = {
  get: <T,>(path: string) => request(path).then((r) => r.json() as Promise<T>),
  send: <T,>(path: string, body?: unknown, method = 'POST') =>
    request(path, {
      method,
      headers: body ? { 'Content-Type': 'application/json' } : {},
      body: body ? JSON.stringify(body) : undefined,
    }).then((r) => (r.status === 204 ? (null as T) : (r.json() as Promise<T>))),
  upload: <T,>(path: string, file: File) => {
    const form = new FormData()
    form.append('file', file)
    return request(path, { method: 'POST', body: form }).then((r) => r.json() as Promise<T>)
  },
  async download(path: string, filename: string) {
    const blob = await (await request(path)).blob()
    const link = document.createElement('a')
    link.href = URL.createObjectURL(blob)
    link.download = filename
    link.click()
    URL.revokeObjectURL(link.href)
  },
}

/** Load a GET endpoint and reload it when the path changes. */
export function useData<T>(path: string) {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState('')
  const [version, setVersion] = useState(0)
  useEffect(() => {
    let live = true
    setError('')
    api.get<T>(path).then((d) => live && setData(d)).catch((e) => live && setError(e.message))
    return () => { live = false }
  }, [path, version])
  const reload = useCallback(() => setVersion((v) => v + 1), [])
  return { data, error, reload }
}
