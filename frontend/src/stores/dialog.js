// App-styled replacements for window.confirm / window.prompt (promise based).
import { reactive } from 'vue'

export const dialog = reactive({ open: false, kind: 'confirm', title: '', message: '', confirmText: 'OK', danger: false, value: '', placeholder: '', resolve: null })

export function confirmDialog({ title = 'Are you sure?', message = '', confirmText = 'Confirm', danger = false } = {}) {
  return new Promise((resolve) => Object.assign(dialog, { open: true, kind: 'confirm', title, message, confirmText, danger, resolve }))
}
export function promptDialog({ title = 'Enter a value', message = '', placeholder = '', value = '', confirmText = 'Save' } = {}) {
  return new Promise((resolve) => Object.assign(dialog, { open: true, kind: 'prompt', title, message, placeholder, value, confirmText, danger: false, resolve }))
}
export function closeDialog(result) {
  const r = dialog.resolve
  dialog.open = false
  dialog.resolve = null
  r?.(result)
}
