<script setup>
// One POS Settings (manager only). Stored in the "One POS Settings" doctype.
import { ref, computed, onMounted, onBeforeUnmount, watch } from 'vue'
import { confirmDialog } from '@/stores/dialog'
import { api } from '@/api'
import { fmtDateTime } from '@/utils/format'
import { useSession } from '@/stores/session'
import { toast, toastError } from '@/stores/toast'
import { PALETTES, applyBrand } from '@/stores/ui'
import { Loader2, Save, Plus, Trash2, ShoppingCart, Receipt, Wallet, Undo2, Banknote, Tag, ImagePlus, X, Undo, Palette, Check, DatabaseBackup, Download, RefreshCw, Code2, FileText, Sparkles, ExternalLink } from 'lucide-vue-next'

const s = useSession()
const form = ref(null)
const original = ref('')
const accounts = ref([])
const masters = ref({ item_groups: [], uoms: [] })
const saving = ref(false)
const tab = ref('look')
const logoInput = ref(null)
const promoInput = ref(null)

const TABS = [
  { key: 'look', label: 'Look & POS screen', icon: Palette },
  { key: 'billing', label: 'Billing', icon: ShoppingCart },
  { key: 'receipt', label: 'Receipt', icon: Receipt },
  { key: 'shift', label: 'Shift', icon: Wallet },
  { key: 'returns', label: 'Returns & exchange', icon: Undo2 },
  { key: 'expenses', label: 'Expenses', icon: Banknote },
  { key: 'other', label: 'Labels & import', icon: Tag },
  { key: 'backup', label: 'Backup', icon: DatabaseBackup },
]
const LABEL_SIZES = { '38x25': '38 × 25 mm roll', '50x25': '50 × 25 mm roll', '50x30': '50 × 30 mm roll', '58x40': '58 × 40 mm roll', a4_24: 'A4 · 24 stickers', a4_40: 'A4 · 40 stickers' }

onMounted(async () => {
  try {
    const [st, acc, m] = await Promise.all([api.getSettings(), api.expenseAccounts(s.profileName), api.masters()])
    form.value = st
    original.value = JSON.stringify(st)
    accounts.value = acc
    masters.value = m
  } catch (e) { toastError(e) }
})
const dirty = computed(() => form.value && JSON.stringify(form.value) !== original.value)

async function save() {
  saving.value = true
  try {
    form.value = await api.saveSettings(form.value)
    original.value = JSON.stringify(form.value)
    await s.reloadProfile()
    toast('Settings saved')
  } catch (e) { toastError(e) } finally { saving.value = false }
}
// ---------------------------------------------------------------- receipt design
const DESIGNS = [
  { key: 'builtin', label: 'One POS receipt', icon: Receipt, hint: 'Ready-made thermal receipt. Uses the logo, header and footer above.' },
  { key: 'custom', label: 'Custom HTML / CSS', icon: Code2, hint: 'Your own layout in HTML + CSS with Jinja values like {{ doc.grand_total }}.' },
  { key: 'print_format', label: 'ERPNext Print Format', icon: FileText, hint: 'Any Sales Invoice Print Format made in ERPNext (Print Format Builder or HTML).' },
]
const printFormats = ref([])
const preview = ref({ html: null, error: '', invoice: '', loading: false })
let previewTimer = null
async function loadPreview() {
  const f = form.value
  if (!f || f.receipt_design === 'builtin') return
  if (f.receipt_design === 'print_format' && !f.receipt_print_format) { preview.value = { html: null, error: 'Choose a Print Format', invoice: '' }; return }
  preview.value.loading = true
  try {
    const r = await api.previewReceipt({ design: f.receipt_design, template: f.can_edit_template ? f.receipt_html : undefined, print_format: f.receipt_print_format })
    preview.value = { html: r.html, error: r.error || '', invoice: r.invoice, loading: false }
  } catch (e) { preview.value = { html: null, error: e.message, invoice: '', loading: false } }
}
watch(() => form.value && [form.value.receipt_design, form.value.receipt_html, form.value.receipt_print_format, tab.value], () => {
  if (tab.value !== 'receipt') return
  clearTimeout(previewTimer)
  previewTimer = setTimeout(loadPreview, 600)
}, { deep: true })
async function loadStarter() {
  if ((form.value.receipt_html || '').trim() && !(await confirmDialog({ title: 'Replace the template?', message: 'Your current template text will be replaced by the starter template.', confirmText: 'Replace' }))) return
  try { form.value.receipt_html = await api.starterTemplate() } catch (e) { toastError(e) }
}
async function pickDesign(k) {
  form.value.receipt_design = k
  if (k === 'custom' && !(form.value.receipt_html || '').trim() && form.value.can_edit_template) form.value.receipt_html = await api.starterTemplate()
  if (k === 'print_format' && !printFormats.value.length) printFormats.value = await api.printFormats().catch(() => [])
}
function onTab(e) { // let Tab insert spaces in the template editor
  const t = e.target; const st = t.selectionStart
  t.setRangeText('  ', st, t.selectionEnd, 'end')
  form.value.receipt_html = t.value
}

// ---------------------------------------------------------------- backups
const backups = ref([])
const backupRunning = ref(false)
const backupBusy = ref(false)
let backupPoll = null
async function loadBackups() {
  try {
    const r = await api.listBackups()
    backups.value = r.backups
    backupRunning.value = r.running
    clearTimeout(backupPoll)
    if (r.running) backupPoll = setTimeout(loadBackups, 3000)
  } catch (e) { toastError(e) }
}
async function startBackup(withFiles) {
  backupBusy.value = true
  try {
    await api.createBackup(withFiles)
    toast(withFiles ? 'Backup with files started. It can take a few minutes.' : 'Backup started')
    backupRunning.value = true
    backupPoll = setTimeout(loadBackups, 2500)
  } catch (e) { toastError(e) } finally { backupBusy.value = false }
}
async function removeBackup(b) {
  if (!(await confirmDialog({ title: 'Delete this backup?', message: `Backup of ${b.created} will be removed from the server. This cannot be undone.`, confirmText: 'Delete', danger: true }))) return
  try { await api.deleteBackup(b.stamp); toast('Backup deleted'); loadBackups() } catch (e) { toastError(e) }
}
function size(n) { return n > 1048576 ? `${(n / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB` }
const KIND = { database: 'Database', files: 'Public files', private: 'Private files', config: 'Site config' }
watch(tab, (t) => {
  if (t === 'backup') loadBackups()
  if (t === 'receipt') {
    if (form.value?.receipt_design === 'print_format' && !printFormats.value.length) api.printFormats().then((r) => (printFormats.value = r)).catch(() => {})
    loadPreview()
  }
})
onBeforeUnmount(() => { clearTimeout(backupPoll); clearTimeout(previewTimer) })

function reset() { form.value = JSON.parse(original.value); applyBrand(form.value.theme_color || 'blue') }
function pickColor(c) { form.value.theme_color = c; applyBrand(c) } // live preview; saved with the rest
function addCategory() { form.value.expense_categories.push({ category: '', account: accounts.value.find((a) => /misc/i.test(a.name))?.name || accounts.value[0]?.name || '' }) }
async function onPromo(e) {
  const f = e.target.files?.[0]
  e.target.value = ''
  if (!f) return
  try {
    const r = await api.uploadLogo(f, 'promo_image')
    form.value.promo_image = r.promo_image
    const o = JSON.parse(original.value); o.promo_image = r.promo_image; original.value = JSON.stringify(o)
    await s.reloadProfile()
    toast('Banner image uploaded')
  } catch (err) { toastError(err) }
}
async function onLogo(e) {
  const f = e.target.files?.[0]
  e.target.value = ''
  if (!f) return
  try {
    const r = await api.uploadLogo(f)
    form.value.receipt_logo = r.receipt_logo
    const o = JSON.parse(original.value); o.receipt_logo = r.receipt_logo; original.value = JSON.stringify(o)
    await s.reloadProfile()
    toast('Logo uploaded')
  } catch (err) { toastError(err) }
}
</script>

<template>
  <div class="mx-auto max-w-5xl p-4">
    <div v-if="!form" class="flex justify-center p-10"><Loader2 class="h-6 w-6 animate-spin text-slate-400" /></div>
    <div v-else class="grid gap-4 md:grid-cols-[13rem_1fr]">
      <nav class="card h-fit p-2">
        <button v-for="t in TABS" :key="t.key" class="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm font-medium"
          :class="tab === t.key ? 'bg-slate-900 text-white' : 'text-slate-600 hover:bg-slate-100'" @click="tab = t.key">
          <component :is="t.icon" class="h-4 w-4" /> {{ t.label }}
        </button>
      </nav>

      <div class="card p-6">
        <!-- LOOK -->
        <div v-if="tab === 'look'" class="space-y-6">
          <h2 class="text-lg font-semibold">Look &amp; POS screen</h2>
          <div>
            <label class="label">Brand colour</label>
            <div class="flex flex-wrap gap-3">
              <button v-for="(pal, name) in PALETTES" :key="name" class="flex flex-col items-center gap-1 text-xs capitalize text-slate-600" @click="pickColor(name)">
                <span class="flex h-11 w-11 items-center justify-center rounded-full text-white shadow-sm ring-offset-2 transition"
                  :style="{ background: `linear-gradient(135deg, ${pal[4]}, ${pal[7]})` }" :class="form.theme_color === name ? 'ring-2 ring-slate-900' : ''">
                  <Check v-if="form.theme_color === name" class="h-5 w-5" />
                </span>{{ name }}
              </button>
            </div>
            <p class="mt-2 text-xs text-slate-500">Applies to every counter after saving. Blue and teal both work well with the dark sidebar.</p>
          </div>
          <div class="grid gap-4 sm:grid-cols-2">
            <div>
              <label class="label">Low stock badge below (qty)</label>
              <input v-model.number="form.low_stock_threshold" type="number" min="0" step="any" class="input" />
              <p class="mt-1 text-xs text-slate-500">Items show "Low Stock" at or below this quantity (or the item's re-order level, if set).</p>
            </div>
          </div>
          <div class="rounded-xl border border-slate-200 p-4">
            <label class="setting mb-4"><input v-model="form.promo_enabled" type="checkbox" :true-value="1" :false-value="0" />
              <span><b>Show promo banner on the billing screen</b><small>Hidden automatically in full-screen counter mode.</small></span></label>
            <div class="grid gap-4 sm:grid-cols-2" :class="form.promo_enabled ? '' : 'pointer-events-none opacity-50'">
              <div><label class="label">Title</label><input v-model="form.promo_title" class="input" placeholder="Winter Sale · Flat 20% Off" /></div>
              <div><label class="label">Subtitle</label><input v-model="form.promo_subtitle" class="input" placeholder="On all jackets & sweaters" /></div>
              <div><label class="label">Coupon to apply (optional)</label><input v-model="form.promo_coupon" class="input" placeholder="e.g. WINTER20" />
                <p class="mt-1 text-xs text-slate-500">ERPNext Coupon Code. Cashiers can apply it from the banner.</p></div>
              <div>
                <label class="label">Banner image (optional)</label>
                <div class="flex items-center gap-2">
                  <div class="flex h-12 w-20 items-center justify-center overflow-hidden rounded-lg bg-slate-50 ring-1 ring-slate-200">
                    <img v-if="form.promo_image" :src="form.promo_image" class="h-full w-full object-cover" alt="" />
                    <ImagePlus v-else class="h-4 w-4 text-slate-400" />
                  </div>
                  <button class="btn-secondary" @click="promoInput.click()">Upload</button>
                  <button v-if="form.promo_image" class="btn-ghost text-rose-600" @click="form.promo_image = ''"><X class="h-4 w-4" /></button>
                  <input ref="promoInput" type="file" accept="image/*" class="hidden" @change="onPromo" />
                </div>
              </div>
            </div>
            <div v-if="form.promo_enabled && form.promo_title" class="on-brand mt-4 flex items-center gap-4 rounded-2xl bg-gradient-to-r from-brand-700 via-brand-600 to-brand-400 px-5 py-3 text-white">
              <div class="min-w-0 flex-1"><div class="truncate text-lg font-bold">{{ form.promo_title }}</div><div class="truncate text-sm opacity-80">{{ form.promo_subtitle }}</div></div>
              <span v-if="form.promo_coupon" class="rounded-xl bg-white/15 px-3 py-1.5 text-sm font-semibold ring-1 ring-white/40">Use {{ form.promo_coupon }}</span>
              <img v-if="form.promo_image" :src="form.promo_image" class="h-14 w-20 rounded-lg object-cover" alt="" />
            </div>
          </div>
        </div>

        <!-- BILLING -->
        <div v-else-if="tab === 'billing'" class="space-y-5">
          <h2 class="text-lg font-semibold">Billing</h2>
          <label class="setting"><input v-model="form.show_images" type="checkbox" :true-value="1" :false-value="0" /><span><b>Show item pictures</b><small>Default for new devices; each cashier can still toggle it.</small></span></label>
          <label class="setting"><input v-model="form.require_customer" type="checkbox" :true-value="1" :false-value="0" /><span><b>Customer required on every sale</b><small>The walk-in customer is not accepted.</small></span></label>
          <label class="setting"><input v-model="form.block_zero_price" type="checkbox" :true-value="1" :false-value="0" /><span><b>Block items with zero price</b><small>Stops selling items whose selling price was never set.</small></span></label>
          <label class="setting"><input v-model="form.auto_print" type="checkbox" :true-value="1" :false-value="0" /><span><b>Print receipt automatically</b><small>Opens the print dialog right after each sale.</small></span></label>
          <div class="max-w-xs"><label class="label">Maximum discount for cashiers (%)</label><input v-model.number="form.cashier_max_discount" type="number" min="0" max="100" step="any" class="input" />
            <p class="mt-1 text-xs text-slate-500">0 = no extra limit. Cashiers can only discount if the POS Profile allows discount change.</p></div>
        </div>

        <!-- RECEIPT -->
        <div v-else-if="tab === 'receipt'" class="space-y-5">
          <h2 class="text-lg font-semibold">Receipt</h2>
          <div>
            <label class="label">Receipt design</label>
            <div class="grid gap-2 sm:grid-cols-3">
              <button v-for="d in DESIGNS" :key="d.key" class="rounded-xl p-3 text-left ring-1 transition"
                :class="form.receipt_design === d.key ? 'bg-brand-50 ring-2 ring-brand-500' : 'ring-slate-200 hover:ring-slate-300'" @click="pickDesign(d.key)">
                <div class="flex items-center gap-2 text-sm font-semibold"><component :is="d.icon" class="h-4 w-4 text-brand-600" /> {{ d.label }}</div>
                <div class="mt-1 text-xs text-slate-500">{{ d.hint }}</div>
              </button>
            </div>
          </div>

          <div v-if="form.receipt_design !== 'builtin'" class="grid gap-4 lg:grid-cols-[1fr_330px]">
            <div class="min-w-0 space-y-2">
              <template v-if="form.receipt_design === 'custom'">
                <div class="flex items-center justify-between gap-2">
                  <label class="label mb-0">Template (HTML + CSS + Jinja)</label>
                  <button v-if="form.can_edit_template" class="btn-ghost text-sm" @click="loadStarter"><Sparkles class="h-4 w-4" /> Starter template</button>
                </div>
                <textarea v-model="form.receipt_html" :readonly="!form.can_edit_template" spellcheck="false" rows="22"
                  class="input font-mono text-[12px] leading-5" :class="form.can_edit_template ? '' : 'bg-slate-50 text-slate-500'" @keydown.tab.prevent="onTab" />
                <p v-if="!form.can_edit_template" class="rounded-lg bg-amber-50 p-2 text-xs text-amber-800">
                  Only a System Manager (for example Administrator) can change this template, because it runs on the server. You can still choose this design and preview it.
                </p>
                <details class="rounded-lg bg-slate-50 p-3 text-xs text-slate-600">
                  <summary class="cursor-pointer font-medium text-slate-700">Values you can use</summary>
                  <div v-pre class="mt-2 grid gap-1 font-mono sm:grid-cols-2">
                    <span>{{ doc.name }} · invoice no.</span><span>{{ doc.customer_name }}</span>
                    <span>{% for d in doc.items %} … {% endfor %}</span><span>{{ d.item_name }} {{ qty(d.qty) }} {{ money(d.amount) }}</span>
                    <span>{{ money(doc.grand_total) }}</span><span>{{ doc.discount_amount }} {{ doc.coupon_code }}</span>
                    <span>{% for p in doc.payments %}</span><span>{{ doc.change_amount }}</span>
                    <span>{{ inv.cashier }} · cashier name</span><span>{{ company.company_name }} {{ company.tax_id }}</span>
                    <span>{{ settings.receipt_logo }}</span><span>{{ settings.receipt_footer }} {{ address }}</span>
                  </div>
                  <p class="mt-2">Put your CSS in a <code>&lt;style&gt;</code> tag. Set the paper with <code>@page { size: 80mm auto; margin: 2mm; }</code>.</p>
                </details>
              </template>
              <template v-else>
                <label class="label">Print Format (Sales Invoice)</label>
                <select v-model="form.receipt_print_format" class="input">
                  <option value="">Choose…</option>
                  <option v-for="pf in printFormats" :key="pf" :value="pf">{{ pf }}</option>
                </select>
                <div class="flex flex-wrap gap-3 text-sm">
                  <a v-if="form.receipt_print_format" :href="`/app/print-format/${encodeURIComponent(form.receipt_print_format)}`" target="_blank" class="inline-flex items-center gap-1 text-brand-700 hover:underline"><ExternalLink class="h-3.5 w-3.5" /> Edit in ERPNext</a>
                  <a href="/app/print-format/new?doc_type=Sales%20Invoice" target="_blank" class="inline-flex items-center gap-1 text-brand-700 hover:underline"><ExternalLink class="h-3.5 w-3.5" /> New Print Format</a>
                </div>
                <p class="text-xs text-slate-500">Print Formats are made in ERPNext (Print Format Builder, or "Custom Format" with your own HTML/CSS). For thermal printers set the page size in its CSS.</p>
              </template>
            </div>
            <div>
              <div class="mb-1 flex items-center justify-between">
                <span class="label mb-0">Preview <span v-if="preview.invoice" class="font-normal text-slate-400">· {{ preview.invoice }}</span></span>
                <button class="btn-ghost p-1" title="Refresh preview" @click="loadPreview"><RefreshCw class="h-4 w-4" :class="preview.loading ? 'animate-spin' : ''" /></button>
              </div>
              <div class="max-h-[34rem] overflow-auto rounded-xl bg-slate-100 p-2">
                <pre v-if="preview.error" class="whitespace-pre-wrap rounded-lg bg-rose-50 p-2 text-xs text-rose-700">{{ preview.error }}</pre>
                <iframe v-else-if="preview.html" :srcdoc="preview.html" class="force-light mx-auto block h-[32rem] w-full border-0 bg-white" title="Receipt preview" />
                <div v-else class="flex h-40 items-center justify-center text-slate-400"><Loader2 class="h-5 w-5 animate-spin" /></div>
              </div>
            </div>
          </div>
          <div class="flex items-center gap-4">
            <div class="flex h-20 w-32 items-center justify-center overflow-hidden rounded-lg bg-slate-50 ring-1 ring-slate-200">
              <img v-if="form.receipt_logo" :src="form.receipt_logo" class="max-h-full max-w-full object-contain" alt="" />
              <span v-else class="text-xs text-slate-400">No logo</span>
            </div>
            <div class="flex gap-2">
              <button class="btn-secondary" @click="logoInput.click()"><ImagePlus class="h-4 w-4" /> Upload logo</button>
              <button v-if="form.receipt_logo" class="btn-ghost text-rose-600" @click="form.receipt_logo = ''"><X class="h-4 w-4" /> Remove</button>
              <input ref="logoInput" type="file" accept="image/*" class="hidden" @change="onLogo" />
            </div>
          </div>
          <div class="grid gap-4 sm:grid-cols-2">
            <div class="sm:col-span-2"><label class="label">Header text</label><textarea v-model="form.receipt_header" rows="2" class="input" placeholder="e.g. Main Bazaar, Lahore" /></div>
            <div><label class="label">Phone</label><input v-model="form.receipt_phone" class="input" placeholder="0300-1234567" /></div>
            <div><label class="label">Paper width</label><select v-model="form.paper_width" class="input"><option>80mm</option><option>58mm</option></select></div>
            <div class="sm:col-span-2"><label class="label">Footer text</label><textarea v-model="form.receipt_footer" rows="2" class="input" placeholder="Thank you for shopping with us! / خریداری کا شکریہ" /></div>
          </div>
          <label class="setting"><input v-model="form.receipt_show_address" type="checkbox" :true-value="1" :false-value="0" /><span><b>Show company address</b></span></label>
          <label class="setting"><input v-model="form.receipt_show_tax_id" type="checkbox" :true-value="1" :false-value="0" /><span><b>Show NTN / tax ID</b></span></label>
        </div>

        <!-- BACKUP -->
        <div v-else-if="tab === 'backup'" class="space-y-5">
          <h2 class="text-lg font-semibold">Backup</h2>
          <div class="flex flex-wrap items-center gap-2">
            <button class="btn-primary" :disabled="backupRunning || backupBusy" @click="startBackup(false)"><DatabaseBackup class="h-4 w-4" /> Backup now</button>
            <button class="btn-secondary" :disabled="backupRunning || backupBusy" @click="startBackup(true)">Backup with files (pictures, logos)</button>
            <span v-if="backupRunning" class="inline-flex items-center gap-1.5 text-sm text-slate-500"><Loader2 class="h-4 w-4 animate-spin" /> Backup running…</span>
          </div>
          <p class="text-xs text-slate-500">"Backup now" saves the whole database (all items, sales, stock, accounts). Download it and keep a copy on a USB drive or Google Drive. Copies on the server are removed after {{ form.backup_keep_days || 7 }} days.</p>

          <div class="overflow-hidden rounded-xl ring-1 ring-slate-200">
            <table class="table">
              <thead><tr><th>Backup</th><th>Files</th><th class="text-right">Size</th><th class="w-10"></th></tr></thead>
              <tbody>
                <tr v-if="!backups.length"><td colspan="4" class="py-6 text-center text-slate-400">No backups on the server yet</td></tr>
                <tr v-for="b in backups" :key="b.stamp">
                  <td class="whitespace-nowrap">{{ fmtDateTime(b.created) }}</td>
                  <td>
                    <div class="flex flex-wrap gap-1.5">
                      <a v-for="f in b.files" :key="f.name" :href="api.backupUrl(f.name)" download
                        class="inline-flex items-center gap-1 rounded-lg bg-slate-50 px-2 py-1 text-xs font-medium text-slate-700 ring-1 ring-slate-200 hover:text-brand-700 hover:ring-brand-300">
                        <Download class="h-3.5 w-3.5" /> {{ KIND[f.kind] || f.kind }} <span class="text-slate-400">{{ size(f.size) }}</span>
                      </a>
                    </div>
                  </td>
                  <td class="text-right text-slate-500">{{ size(b.size) }}</td>
                  <td><button class="rounded p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600" title="Delete" @click="removeBackup(b)"><Trash2 class="h-4 w-4" /></button></td>
                </tr>
              </tbody>
            </table>
          </div>

          <div class="rounded-xl border border-slate-200 p-4">
            <label class="setting"><input v-model="form.auto_backup" type="checkbox" :true-value="1" :false-value="0" />
              <span><b>Daily automatic backup</b><small>Runs once a day by the ERPNext scheduler (it must be enabled on the server).</small></span></label>
            <label class="setting mt-3" :class="form.auto_backup ? '' : 'opacity-50'"><input v-model="form.backup_with_files" type="checkbox" :true-value="1" :false-value="0" :disabled="!form.auto_backup" />
              <span><b>Include files in the daily backup</b><small>Bigger and slower; needed to restore item pictures and logos.</small></span></label>
            <div class="mt-3 max-w-xs"><label class="label">Keep backups on the server for (days)</label>
              <input v-model.number="form.backup_keep_days" type="number" min="1" max="365" class="input" /></div>
            <p class="mt-2 text-xs text-slate-500">Save settings after changing these. To restore a backup: <code>bench --site yoursite restore database-file.sql.gz</code></p>
          </div>
        </div>

        <!-- SHIFT -->
        <div v-else-if="tab === 'shift'" class="space-y-5">
          <h2 class="text-lg font-semibold">Shift (POS Opening / Closing)</h2>
          <label class="setting"><input v-model="form.blind_count" type="checkbox" :true-value="1" :false-value="0" /><span><b>Blind cash count for cashiers</b><small>Cashiers don't see expected amounts or totals until the shift is closed.</small></span></label>
          <label class="setting"><input v-model="form.require_opening_amount" type="checkbox" :true-value="1" :false-value="0" /><span><b>Opening cash amount is required</b></span></label>
          <label class="setting"><input v-model="form.manager_can_close_others" type="checkbox" :true-value="1" :false-value="0" /><span><b>Managers can close other users' shifts</b></span></label>
          <div class="max-w-xs"><label class="label">Remarks required when difference is more than</label><input v-model.number="form.difference_remarks_limit" type="number" min="0" step="any" class="input" />
            <p class="mt-1 text-xs text-slate-500">0 = never required.</p></div>
        </div>

        <!-- RETURNS -->
        <div v-else-if="tab === 'returns'" class="space-y-5">
          <h2 class="text-lg font-semibold">Returns &amp; exchange</h2>
          <div class="max-w-xs"><label class="label">Allow returns / exchange within (days)</label><input v-model.number="form.return_days" type="number" min="0" class="input" />
            <p class="mt-1 text-xs text-slate-500">0 = no limit. Managers can always return.</p></div>
          <label class="setting"><input v-model="form.cashier_can_return" type="checkbox" :true-value="1" :false-value="0" /><span><b>Cashiers can make returns and exchanges</b><small>Off = only managers.</small></span></label>
          <label class="setting"><input v-model="form.refund_original_mode_only" type="checkbox" :true-value="1" :false-value="0" /><span><b>Refund only on the invoice's own payment modes</b><small>A sale paid by JazzCash can't be refunded in cash.</small></span></label>
        </div>

        <!-- EXPENSES -->
        <div v-else-if="tab === 'expenses'" class="space-y-5">
          <h2 class="text-lg font-semibold">Expenses (petty cash)</h2>
          <div class="grid gap-4 sm:grid-cols-2">
            <div><label class="label">Maximum per expense for cashiers</label><input v-model.number="form.expense_max_cashier" type="number" min="0" step="any" class="input" /><p class="mt-1 text-xs text-slate-500">0 = no limit.</p></div>
            <label class="setting self-center"><input v-model="form.expense_require_remarks" type="checkbox" :true-value="1" :false-value="0" /><span><b>Remarks required</b></span></label>
          </div>
          <div>
            <div class="mb-2 flex items-center justify-between"><h3 class="font-medium">Categories</h3><button class="btn-secondary py-1.5" @click="addCategory"><Plus class="h-4 w-4" /> Add category</button></div>
            <table class="table">
              <thead><tr><th>Category</th><th>Expense account (ERPNext)</th><th></th></tr></thead>
              <tbody>
                <tr v-for="(c, i) in form.expense_categories" :key="i">
                  <td><input v-model="c.category" class="input py-1" placeholder="e.g. Tea, Rent, Electricity" /></td>
                  <td><select v-model="c.account" class="input py-1"><option v-for="a in accounts" :key="a.name" :value="a.name">{{ a.name }}</option></select></td>
                  <td class="text-right"><button class="btn-ghost p-1.5 text-rose-600" @click="form.expense_categories.splice(i, 1)"><Trash2 class="h-4 w-4" /></button></td>
                </tr>
                <tr v-if="!form.expense_categories.length"><td colspan="3" class="py-6 text-center text-slate-400">Add categories so cashiers can record expenses</td></tr>
              </tbody>
            </table>
          </div>
        </div>

        <!-- OTHER -->
        <div v-else class="space-y-5">
          <h2 class="text-lg font-semibold">Labels &amp; import</h2>
          <div class="grid gap-4 sm:grid-cols-2">
            <div><label class="label">Default label size</label><select v-model="form.default_label_size" class="input"><option v-for="(v, k) in LABEL_SIZES" :key="k" :value="k">{{ v }}</option></select></div>
            <div />
            <div><label class="label">Default item group for import</label><select v-model="form.import_default_item_group" class="input"><option value="">—</option><option v-for="g in masters.item_groups" :key="g">{{ g }}</option></select></div>
            <div><label class="label">Default UOM for import</label><select v-model="form.import_default_uom" class="input"><option value="">—</option><option v-for="u in masters.uoms" :key="u">{{ u }}</option></select></div>
          </div>
        </div>
      </div>
    </div>

    <div v-if="dirty" class="sticky bottom-4 mt-4 flex items-center justify-between rounded-xl bg-slate-900 px-4 py-3 text-white shadow-lg">
      <span class="text-sm">You have unsaved changes</span>
      <div class="flex gap-2">
        <button class="btn bg-slate-700 text-white hover:bg-slate-600" @click="reset"><Undo class="h-4 w-4" /> Discard</button>
        <button class="btn-primary" :disabled="saving" @click="save"><Loader2 v-if="saving" class="h-4 w-4 animate-spin" /><Save v-else class="h-4 w-4" /> Save settings</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.setting { display: flex; align-items: flex-start; gap: .75rem; cursor: pointer; }
.setting input { margin-top: .2rem; width: 1rem; height: 1rem; accent-color: var(--color-brand-600, #0d9488); }
.setting span { display: flex; flex-direction: column; font-size: .875rem; color: #0f172a; }
.setting b { font-weight: 500; }
.setting small { color: #64748b; font-size: .75rem; }
</style>
