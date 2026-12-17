import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { month } from '../lib/format'
import type { Bucket } from '../lib/types'
import { COLOR, Empty, LABELS, title } from './ui'

const axis = { fontSize: 12, fill: '#5b6579' }

export function Trend({ data, lines = false }: { data: Bucket[]; lines?: boolean }) {
  if (!data.length) return <Empty>No dated reviews in this period.</Empty>
  const shared = [
    <CartesianGrid key="g" stroke="#eef0f4" vertical={false} />,
    <XAxis key="x" dataKey="period" tickFormatter={month} tick={axis} tickLine={false} minTickGap={16} />,
    <YAxis key="y" tick={axis} tickLine={false} axisLine={false} width={30} allowDecimals={false} />,
    <Tooltip key="t" labelFormatter={(v) => month(String(v))} />,
  ]
  return (
    <ResponsiveContainer width="100%" height={240}>
      {lines ? (
        <LineChart data={data}>
          {shared}
          {(['positive', 'negative'] as const).map((l) => <Line key={l} dataKey={l} name={title(l)} stroke={COLOR[l]} strokeWidth={2} dot={false} />)}
        </LineChart>
      ) : (
        <BarChart data={data}>
          {shared}
          {LABELS.map((l) => <Bar key={l} dataKey={l} name={title(l)} stackId="a" fill={COLOR[l]} />)}
        </BarChart>
      )}
    </ResponsiveContainer>
  )
}

export function Counts({ data, x }: { data: object[]; x: string }) {
  return (
    <ResponsiveContainer width="100%" height={240}>
      <BarChart data={data}>
        <CartesianGrid stroke="#eef0f4" vertical={false} />
        <XAxis dataKey={x} tick={axis} tickLine={false} />
        <YAxis tick={axis} tickLine={false} axisLine={false} width={30} allowDecimals={false} />
        <Tooltip />
        <Bar dataKey="count" name="Reviews" fill="#2540c9" radius={[3, 3, 0, 0]} />
      </BarChart>
    </ResponsiveContainer>
  )
}

/** Horizontal stacked bars, one row per product, category or aspect. */
export function Stacked({ data, name, keys = LABELS }: { data: object[]; name: string; keys?: readonly (keyof typeof COLOR)[] }) {
  return (
    <ResponsiveContainer width="100%" height={Math.max(160, data.length * 34 + 30)}>
      <BarChart data={data} layout="vertical">
        <XAxis type="number" tick={axis} tickLine={false} allowDecimals={false} />
        <YAxis type="category" dataKey={name} tick={axis} width={150} tickLine={false}
          tickFormatter={(v: string) => (v.length > 22 ? `${v.slice(0, 21)}…` : v)} />
        <Tooltip />
        {keys.map((l) => <Bar key={l} dataKey={l} name={title(l)} stackId="a" fill={COLOR[l]} />)}
      </BarChart>
    </ResponsiveContainer>
  )
}
