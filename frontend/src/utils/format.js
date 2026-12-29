import { useSession } from '@/stores/session'

export function money(v, withSymbol = true) {
  const s = useSession()
  const n = Number(v || 0)
  const num = n.toLocaleString('en-PK', { minimumFractionDigits: 0, maximumFractionDigits: 2 })
  // the rupee sign is written as "Rs": receipt / printer fonts often lack the ₨ glyph
  const sym = String(s.profile?.currency_symbol || '').replace('\u20a8', 'Rs')
  return withSymbol ? `${sym} ${num}`.trim() : num
}

export function qty(v) {
  return Number(v || 0).toLocaleString('en-PK', { maximumFractionDigits: 3 })
}

export function today() {
  const d = new Date()
  return iso(d)
}

export function iso(d) {
  const z = new Date(d.getTime() - d.getTimezoneOffset() * 60000)
  return z.toISOString().slice(0, 10)
}

export function daysAgo(n) {
  const d = new Date()
  d.setDate(d.getDate() - n)
  return iso(d)
}

export function fmtDate(s) {
  if (!s) return ''
  const d = new Date(String(s).slice(0, 10) + 'T00:00:00')
  return d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' })
}

export function debounce(fn, ms = 300) {
  let t
  return (...a) => {
    clearTimeout(t)
    t = setTimeout(() => fn(...a), ms)
  }
}

export function downloadCSV(filename, rows, columns) {
  const esc = (v) => {
    const s = v == null ? '' : String(v)
    return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s
  }
  const lines = [columns.map((c) => esc(c.label)).join(',')]
  for (const r of rows) lines.push(columns.map((c) => esc(r[c.key])).join(','))
  const blob = new Blob(['﻿' + lines.join('\n')], { type: 'text/csv;charset=utf-8' })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = filename
  a.click()
  URL.revokeObjectURL(a.href)
}

export function fmtDateTime(s) {
  if (!s) return ''
  const d = new Date(String(s).replace(' ', 'T'))
  if (isNaN(d)) return s
  return d.toLocaleString('en-GB', { day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit', hour12: true })
}
