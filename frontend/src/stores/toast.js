import { reactive } from 'vue'

export const toasts = reactive([])
let id = 0

export function toast(message, type = 'success', ms = 3500) {
  const t = { id: ++id, message, type }
  toasts.push(t)
  setTimeout(() => {
    const i = toasts.findIndex((x) => x.id === t.id)
    if (i >= 0) toasts.splice(i, 1)
  }, ms)
}

export const toastError = (e) => toast(e?.message || String(e), 'error', 6000)
