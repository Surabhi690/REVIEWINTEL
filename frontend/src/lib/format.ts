/** "3 days ago" style labels. An unknown date stays unknown. */
export function ago(value: string | null): string {
  if (!value) return 'Date unknown'
  const [y, m, d] = value.slice(0, 10).split('-').map(Number)
  const now = new Date()
  const days = Math.round((Date.UTC(now.getFullYear(), now.getMonth(), now.getDate()) - Date.UTC(y, m - 1, d)) / 86400000)
  if (days <= 0) return 'Today'
  if (days === 1) return 'Yesterday'
  if (days < 14) return `${days} days ago`
  if (days < 60) return `${Math.floor(days / 7)} weeks ago`
  if (days < 365) return `${Math.floor(days / 30)} months ago`
  const years = Math.floor(days / 365)
  return years === 1 ? '1 year ago' : `${years} years ago`
}

export const money = (value: number | null, currency = 'INR') =>
  value == null ? 'Price not available'
    : new Intl.NumberFormat('en-IN', { style: 'currency', currency: /^[A-Z]{3}$/.test(currency) ? currency : 'INR', maximumFractionDigits: 0 }).format(value)

export const month = (period: string) => {
  const [y, m, d] = period.split('-').map(Number)
  return new Date(y, m - 1, d || 1).toLocaleDateString('en-IN', d ? { day: 'numeric', month: 'short' } : { month: 'short', year: '2-digit' })
}

/** The server stores UTC without a zone suffix. */
const parse = (value: string) => new Date(/Z|[+-]\d\d:\d\d$/.test(value) ? value : `${value}Z`)
export const day = (value: string) => parse(value).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })
export const dayTime = (value: string) => parse(value).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })

/** Today in the visitor's own time zone, as yyyy-mm-dd. */
export const localDate = (d = new Date()) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
