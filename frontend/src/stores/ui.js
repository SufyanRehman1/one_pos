// UI preferences kept per device: theme, sidebar, counter (full-screen) mode, scan sound.
import { reactive, watch } from 'vue'

const read = (k, d) => { try { return localStorage.getItem(k) ?? d } catch { return d } }
const write = (k, v) => { try { localStorage.setItem(k, v) } catch { /* private mode */ } }

export const ui = reactive({
  theme: read('one_pos_theme', 'light'), // light | dark | system
  dark: false,
  sidebarCollapsed: read('one_pos_sidebar', '0') === '1',
  counterMode: false,
  sound: read('one_pos_sound', '1') === '1',
  showCost: false, // buying prices / cost are hidden until the eye is clicked (resets on page change)
})

// ---- brand colour (One POS Settings → Look)
export const PALETTES = {
  onepos: ['#ebfdf6', '#cff9e8', '#a2f0d4', '#67e0bb', '#2fc89e', '#11ad86', '#0b8e6f', '#0a725b', '#0b5b4a', '#0b4b3e', '17 173 134'],
  blue: ['#eff6ff', '#dbeafe', '#bfdbfe', '#93c5fd', '#60a5fa', '#3b82f6', '#2563eb', '#1d4ed8', '#1e40af', '#1e3a8a', '59 130 246'],
  teal: ['#f0fdfa', '#ccfbf1', '#99f6e4', '#5eead4', '#2dd4bf', '#14b8a6', '#0d9488', '#0f766e', '#115e59', '#134e4a', '20 184 166'],
  indigo: ['#eef2ff', '#e0e7ff', '#c7d2fe', '#a5b4fc', '#818cf8', '#6366f1', '#4f46e5', '#4338ca', '#3730a3', '#312e81', '99 102 241'],
  violet: ['#f5f3ff', '#ede9fe', '#ddd6fe', '#c4b5fd', '#a78bfa', '#8b5cf6', '#7c3aed', '#6d28d9', '#5b21b6', '#4c1d95', '139 92 246'],
  emerald: ['#ecfdf5', '#d1fae5', '#a7f3d0', '#6ee7b7', '#34d399', '#10b981', '#059669', '#047857', '#065f46', '#064e3b', '16 185 129'],
  rose: ['#fff1f2', '#ffe4e6', '#fecdd3', '#fda4af', '#fb7185', '#f43f5e', '#e11d48', '#be123c', '#9f1239', '#881337', '244 63 94'],
  orange: ['#fff7ed', '#ffedd5', '#fed7aa', '#fdba74', '#fb923c', '#f97316', '#ea580c', '#c2410c', '#9a3412', '#7c2d12', '249 115 22'],
  slate: ['#f8fafc', '#f1f5f9', '#e2e8f0', '#cbd5e1', '#94a3b8', '#64748b', '#475569', '#334155', '#1e293b', '#0f172a', '100 116 139'],
}
const STEPS = [50, 100, 200, 300, 400, 500, 600, 700, 800, 900]
export function applyBrand(name) {
  const pal = PALETTES[name] || PALETTES.onepos
  const st = document.documentElement.style
  STEPS.forEach((n, i) => st.setProperty(`--b-${n}`, pal[i]))
  st.setProperty('--b-rgb', pal[10])
  write('one_pos_brand', name in PALETTES ? name : 'onepos')
}
applyBrand(read('one_pos_brand', 'onepos'))

const media = typeof matchMedia === 'function' ? matchMedia('(prefers-color-scheme: dark)') : null
function applyTheme() {
  ui.dark = ui.theme === 'dark' || (ui.theme === 'system' && !!media?.matches)
  document.documentElement.classList.toggle('dark', ui.dark)
  document.querySelector('meta[name=theme-color]')?.setAttribute('content', ui.dark ? '#0d1320' : '#0f172a')
}
applyTheme()
media?.addEventListener?.('change', applyTheme)
watch(() => ui.theme, (v) => { write('one_pos_theme', v); applyTheme() })
watch(() => ui.sidebarCollapsed, (v) => write('one_pos_sidebar', v ? '1' : '0'))
watch(() => ui.sound, (v) => write('one_pos_sound', v ? '1' : '0'))

export function cycleTheme() {
  ui.theme = ui.theme === 'light' ? 'dark' : ui.theme === 'dark' ? 'system' : 'light'
}

// ---- counter mode: hide navigation and go full screen
export async function enterCounterMode() {
  ui.counterMode = true
  try { if (!document.fullscreenElement) await document.documentElement.requestFullscreen?.() } catch { /* not allowed: still hide chrome */ }
}
export async function exitCounterMode() {
  ui.counterMode = false
  try { if (document.fullscreenElement) await document.exitFullscreen?.() } catch { /* ignore */ }
}
document.addEventListener('fullscreenchange', () => { if (!document.fullscreenElement && ui.counterMode) ui.counterMode = false })

// ---- scan sounds (Web Audio, no files)
let ctx
function tone(freq, ms, type = 'sine', vol = 0.08) {
  if (!ui.sound) return
  try {
    ctx = ctx || new (window.AudioContext || window.webkitAudioContext)()
    const o = ctx.createOscillator(); const g = ctx.createGain()
    o.type = type; o.frequency.value = freq; g.gain.value = vol
    o.connect(g); g.connect(ctx.destination)
    o.start(); g.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + ms / 1000); o.stop(ctx.currentTime + ms / 1000)
  } catch { /* audio not available */ }
}
export const beepOk = () => tone(1320, 70, 'square', 0.04)
export const beepError = () => { tone(220, 160, 'sawtooth', 0.05); setTimeout(() => tone(180, 200, 'sawtooth', 0.05), 170) }
