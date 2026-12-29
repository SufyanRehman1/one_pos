<script setup>
// One POS Settings (manager only). Stored in the "One POS Settings" doctype.
import { ref, computed, onMounted, onBeforeUnmount, watch } from 'vue'
import { confirmDialog } from '@/stores/dialog'
import { useRoute, useRouter } from 'vue-router'
import UsersView from '@/views/UsersView.vue'
import { api } from '@/api'
import { fmtDateTime } from '@/utils/format'
import { useSession } from '@/stores/session'
import { toast, toastError } from '@/stores/toast'
import { PALETTES, applyBrand } from '@/stores/ui'
import { Loader2, Save, Plus, Trash2, ShoppingCart, Receipt, Wallet, Undo2, Banknote, Tag, ImagePlus, X, Undo, Palette, Check, DatabaseBackup, Download, ExternalLink, Eye, UserCog, Users } from 'lucide-vue-next'

const s = useSession()
const form = ref(null)
const original = ref('')
const accounts = ref([])
const masters = ref({ item_groups: [], uoms: [] })
const saving = ref(false)
const route = useRoute()
const router = useRouter()
const tab = ref(route.query.tab || 'look')
watch(tab, (t) => router.replace({ query: { ...route.query, tab: t } }))
watch(() => route.query.tab, (t) => { if (t && t !== tab.value) tab.value = t })
const logoInput = ref(null)
const ACCESS = [
  { key: 'cashier_can_items', label: 'Items', text: 'Add and edit items, pictures, variants and barcodes.' },
  { key: 'cashier_can_stock', label: 'Stock', text: 'Stock balance, stock count and transfers.' },
  { key: 'cashier_can_purchase', label: 'Purchase', text: 'Supplier bills, purchase orders and receiving.' },
  { key: 'cashier_can_pricing', label: 'Pricing', text: 'Change selling prices (buying prices stay hidden).' },
  { key: 'cashier_can_labels', label: 'Barcode labels', text: 'Print shelf and product labels.' },
]
const promoInput = ref(null)
const brandInput = ref(null)

const GROUPS = [
  { label: 'Shop', tabs: [
    { key: 'look', label: 'Look & brand', icon: Palette, text: 'Logo, business name, colours and the billing screen' },
    { key: 'receipt', label: 'Receipt', icon: Receipt, text: 'What the printed bill looks like' },
    { key: 'other', label: 'Labels & import', icon: Tag, text: 'Barcode labels and Excel import' },
  ] },
  { label: 'Selling', tabs: [
    { key: 'billing', label: 'Billing', icon: ShoppingCart, text: 'Customers, discounts and stock checks while billing' },
    { key: 'returns', label: 'Returns & exchange', icon: Undo2, text: 'Return period and refunds' },
    { key: 'expenses', label: 'Expenses', icon: Banknote, text: 'Petty cash expense categories and limits' },
    { key: 'shift', label: 'Shift', icon: Wallet, text: 'Opening and closing the counter' },
  ] },
  { label: 'People', tabs: [
    { key: 'users', label: 'Users', icon: Users, text: 'Cashiers, executives and what each one can do' },
    { key: 'access', label: 'Cashier defaults', icon: UserCog, text: 'Access for cashiers who have no access of their own' },
  ] },
  { label: 'System', tabs: [
    { key: 'backup', label: 'Backup', icon: DatabaseBackup, text: 'Site backups and restore' },
  ] },
]
const TABS = GROUPS.flatMap((g) => g.tabs)
const current = computed(() => TABS.find((t) => t.key === tab.value) || TABS[0])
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
    s.brand = { ...s.brand, name: form.value.brand_name || 'OnePOS', custom_logo: !!form.value.brand_logo, mark: form.value.brand_logo || '/assets/one_pos/brand/onepos-mark.png' }
    await s.reloadProfile()
    toast('Settings saved')
  } catch (e) { toastError(e) } finally { saving.value = false }
}
// ---------------------------------------------------------------- receipt design
const printFormats = ref([])
const pfLoaded = ref(false)
async function loadPrintFormats() {
  try { printFormats.value = await api.printFormats() } catch (e) { toastError(e) } finally { pfLoaded.value = true }
}
function pickDesign(k) {
  form.value.receipt_design = k
  if (k === 'print_format' && !pfLoaded.value) loadPrintFormats()
}
async function previewFormat() {
  // ERPNext's own print view of the latest bill, in a new tab
  const w = window.open('', '_blank')
  try {
    const inv = await api.latestReceiptInvoice()
    w.location = `/printview?doctype=Sales%20Invoice&name=${encodeURIComponent(inv)}&format=${encodeURIComponent(form.value.receipt_print_format)}&trigger_print=0`
  } catch (e) { w?.close(); toastError(e) }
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
  if (t === 'receipt' && !pfLoaded.value) loadPrintFormats()
})
onBeforeUnmount(() => clearTimeout(backupPoll))

function reset() { form.value = JSON.parse(original.value); applyBrand(form.value.theme_color || 'onepos') }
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
async function onBrandLogo(e) {
  const f = e.target.files?.[0]
  e.target.value = ''
  if (!f) return
  try {
    const r = await api.uploadLogo(f, 'brand_logo')
    form.value.brand_logo = r.brand_logo
    const o = JSON.parse(original.value); o.brand_logo = r.brand_logo; original.value = JSON.stringify(o)
    s.brand = { ...s.brand, custom_logo: true, mark: r.brand_logo }
    toast('Logo uploaded')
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
  <div class="mx-auto max-w-[1360px] p-4 sm:p-5 lg:p-6">
    <div class="mb-4">
      <h1 class="page-title">Settings</h1>
      <p class="page-sub">How One POS works in your shop. Changes apply to every counter.</p>
    </div>
    <div v-if="!form" class="flex justify-center p-10"><Loader2 class="h-6 w-6 animate-spin text-slate-400" /></div>
    <div v-else class="grid gap-4 lg:grid-cols-[15rem_minmax(0,1fr)]">
      <!-- section menu: a column on wide screens, a scrolling row on phones / tablets -->
      <nav class="card h-fit p-2 lg:sticky lg:top-20">
        <div class="flex gap-1 overflow-x-auto lg:block lg:space-y-3 lg:overflow-visible">
          <div v-for="g in GROUPS" :key="g.label" class="flex gap-1 lg:block lg:space-y-0.5">
            <div class="hidden px-3 pb-1 pt-1 text-[10px] font-semibold uppercase tracking-[0.12em] text-slate-400 lg:block">{{ g.label }}</div>
            <button v-for="t in g.tabs" :key="t.key" class="set-nav" :class="tab === t.key && 'set-nav-on'" @click="tab = t.key">
              <component :is="t.icon" class="h-4 w-4 shrink-0" /><span class="whitespace-nowrap">{{ t.label }}</span>
            </button>
          </div>
        </div>
      </nav>

      <UsersView v-if="tab === 'users'" embedded />
      <div v-else class="card p-5 sm:p-6">
        <div class="mb-5 flex items-start gap-3 border-b border-slate-100 pb-4">
          <span class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-brand-50 text-brand-600"><component :is="current.icon" class="h-5 w-5" /></span>
          <div><h2 class="text-lg font-semibold text-slate-900">{{ current.label }}</h2><p class="text-sm text-slate-500">{{ current.text }}</p></div>
        </div>
        <!-- LOOK -->
        <div v-if="tab === 'look'" class="space-y-6">
          
          <div class="rounded-xl border border-slate-200 p-4">
            <div class="mb-3 font-medium text-slate-900">Business name &amp; logo <span class="text-xs font-normal text-slate-500">· sign-in page and sidebar</span></div>
            <div class="grid gap-4 sm:grid-cols-2">
              <div><label class="label">Business name</label><input v-model="form.brand_name" class="input" maxlength="60" placeholder="OnePOS" /></div>
              <div><label class="label">Sign-in page tagline</label><input v-model="form.brand_tagline" class="input" maxlength="120" placeholder="Billing, stock and reports in one place" /></div>
              <div class="sm:col-span-2">
                <label class="label">Logo</label>
                <div class="flex items-center gap-2">
                  <div class="force-light flex h-12 w-16 items-center justify-center overflow-hidden rounded-xl bg-white p-1 ring-1 ring-slate-200">
                    <img :src="form.brand_logo || '/assets/one_pos/brand/onepos-mark.png'" class="max-h-full max-w-full object-contain" alt="" />
                  </div>
                  <button class="btn-secondary" @click="brandInput.click()">Upload</button>
                  <button v-if="form.brand_logo" class="btn-ghost text-rose-600" @click="form.brand_logo = ''"><X class="h-4 w-4" /> Remove</button>
                  <input ref="brandInput" type="file" accept="image/png,image/jpeg,image/webp" class="hidden" @change="onBrandLogo" />
                  <a href="/login" target="_blank" class="btn-ghost ml-auto text-sm"><ExternalLink class="h-4 w-4" /> Sign-in page</a>
                </div>
                <p class="mt-1 text-xs text-slate-500">Square PNG works best. Empty: the One POS logo. The sign-in page shows the saved values.</p>
              </div>
            </div>
          </div>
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
            <p class="mt-2 text-xs text-slate-500">Applies to every counter after saving. "Onepos" matches the logo.</p>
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

        <!-- CASHIER ACCESS -->
        <div v-else-if="tab === 'access'" class="space-y-5">
          <p class="rounded-xl bg-brand-50 p-3 text-sm text-brand-800">These are the starting access for cashiers. To give one person different access, open <button class="font-semibold underline" @click="tab = 'users'">Users</button> and edit them. Billing, their own shift and own bills are always on.</p>
          <div class="grid gap-3 sm:grid-cols-2">
            <label v-for="a in ACCESS" :key="a.key" class="setting rounded-xl border border-slate-200 p-4">
              <input v-model="form[a.key]" type="checkbox" :true-value="1" :false-value="0" />
              <span><b>{{ a.label }}</b><small>{{ a.text }}</small></span>
            </label>
          </div>
          <p class="rounded-xl bg-slate-50 p-3 text-xs leading-relaxed text-slate-600">
            Cashiers can type a buying price when they add an item or record a purchase, but they never see stored buying prices, margins, profit or stock value.
            Reports, Users, Settings and Import stay with managers. Changes apply when the cashier reloads the page.
          </p>
        </div>

        <!-- BILLING -->
        <div v-else-if="tab === 'billing'" class="space-y-5">
          
          <label class="setting"><input v-model="form.show_images" type="checkbox" :true-value="1" :false-value="0" /><span><b>Show item pictures</b><small>Default for new devices; each cashier can still toggle it.</small></span></label>
          <label class="setting"><input v-model="form.require_customer" type="checkbox" :true-value="1" :false-value="0" /><span><b>Customer required on every sale</b><small>The walk-in customer is not accepted.</small></span></label>
          <label class="setting"><input v-model="form.block_zero_price" type="checkbox" :true-value="1" :false-value="0" /><span><b>Block items with zero price</b><small>Stops selling items whose selling price was never set.</small></span></label>
          <label class="setting"><input v-model="form.auto_print" type="checkbox" :true-value="1" :false-value="0" /><span><b>Print receipt automatically</b><small>Opens the print dialog right after each sale.</small></span></label>
          <div class="max-w-xs"><label class="label">Maximum discount for cashiers (%)</label><input v-model.number="form.cashier_max_discount" type="number" min="0" max="100" step="any" class="input" />
            <p class="mt-1 text-xs text-slate-500">0 = no extra limit. Cashiers can only discount if the POS Profile allows discount change.</p></div>
        </div>

        <!-- RECEIPT -->
        <div v-else-if="tab === 'receipt'" class="space-y-5">
          
          <div class="rounded-xl border border-slate-200 p-4">
            <label class="label">Receipt design</label>
            <div class="grid gap-2 sm:grid-cols-2">
              <label class="flex cursor-pointer items-start gap-2.5 rounded-lg p-3 ring-1" :class="form.receipt_design === 'builtin' ? 'bg-brand-50 ring-2 ring-brand-500' : 'ring-slate-200'">
                <input type="radio" class="mt-0.5" :checked="form.receipt_design === 'builtin'" @change="pickDesign('builtin')" />
                <span><b class="text-sm">One POS receipt</b><small class="block text-xs text-slate-500">Ready-made thermal receipt with the logo, header and footer below.</small></span>
              </label>
              <label class="flex cursor-pointer items-start gap-2.5 rounded-lg p-3 ring-1" :class="form.receipt_design === 'print_format' ? 'bg-brand-50 ring-2 ring-brand-500' : 'ring-slate-200'">
                <input type="radio" class="mt-0.5" :checked="form.receipt_design === 'print_format'" @change="pickDesign('print_format')" />
                <span><b class="text-sm">ERPNext Print Format</b><small class="block text-xs text-slate-500">Make the format in ERPNext, choose it here; bills print with it.</small></span>
              </label>
            </div>
            <div v-if="form.receipt_design === 'print_format'" class="mt-3 flex flex-wrap items-end gap-2">
              <div class="min-w-60 flex-1">
                <label class="label">Print Format</label>
                <select v-model="form.receipt_print_format" class="input">
                  <option value="">Choose…</option>
                  <option v-for="pf in printFormats" :key="pf" :value="pf">{{ pf }}</option>
                </select>
              </div>
              <button class="btn-secondary" :disabled="!form.receipt_print_format" @click="previewFormat"><Eye class="h-4 w-4" /> Preview</button>
              <a v-if="form.receipt_print_format" :href="`/app/print-format/${encodeURIComponent(form.receipt_print_format)}`" target="_blank" class="btn-ghost"><ExternalLink class="h-4 w-4" /> Edit</a>
              <a href="/app/print-format/new?doc_type=Sales%20Invoice" target="_blank" class="btn-ghost"><Plus class="h-4 w-4" /> New format</a>
            </div>
            <p v-if="form.receipt_design === 'print_format' && pfLoaded && !printFormats.length" class="mt-2 text-xs text-amber-700">No Print Format for Sales Invoice yet. Click "New format", make one in ERPNext, then come back and choose it.</p>
          </div>
          <template v-if="form.receipt_design === 'builtin'">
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
          </template>
        </div>

        <!-- BACKUP -->
        <div v-else-if="tab === 'backup'" class="space-y-5">
          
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

          <label class="setting"><input v-model="form.blind_count" type="checkbox" :true-value="1" :false-value="0" /><span><b>Blind cash count for cashiers</b><small>Cashiers don't see expected amounts or totals until the shift is closed.</small></span></label>
          <label class="setting"><input v-model="form.require_opening_amount" type="checkbox" :true-value="1" :false-value="0" /><span><b>Opening cash amount is required</b></span></label>
          <label class="setting"><input v-model="form.manager_can_close_others" type="checkbox" :true-value="1" :false-value="0" /><span><b>Managers can close other users' shifts</b></span></label>
          <div class="max-w-xs"><label class="label">Remarks required when difference is more than</label><input v-model.number="form.difference_remarks_limit" type="number" min="0" step="any" class="input" />
            <p class="mt-1 text-xs text-slate-500">0 = never required.</p></div>
        </div>

        <!-- RETURNS -->
        <div v-else-if="tab === 'returns'" class="space-y-5">
          
          <div class="max-w-xs"><label class="label">Allow returns / exchange within (days)</label><input v-model.number="form.return_days" type="number" min="0" class="input" />
            <p class="mt-1 text-xs text-slate-500">0 = no limit. Managers can always return.</p></div>
          <label class="setting"><input v-model="form.cashier_can_return" type="checkbox" :true-value="1" :false-value="0" /><span><b>Cashiers can make returns and exchanges (default)</b><small>For cashiers without their own access. Change a person in Settings → Users. Cashiers can return any bill of the shop, not only their own.</small></span></label>
          <label class="setting"><input v-model="form.refund_original_mode_only" type="checkbox" :true-value="1" :false-value="0" /><span><b>Refund only on the invoice's own payment modes</b><small>A sale paid by JazzCash can't be refunded in cash.</small></span></label>
        </div>

        <!-- EXPENSES -->
        <div v-else-if="tab === 'expenses'" class="space-y-5">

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
          
          <div class="grid gap-4 sm:grid-cols-2">
            <div><label class="label">Default label size</label><select v-model="form.default_label_size" class="input"><option v-for="(v, k) in LABEL_SIZES" :key="k" :value="k">{{ v }}</option></select></div>
            <div />
            <div><label class="label">Default item group for import</label><select v-model="form.import_default_item_group" class="input"><option value="">—</option><option v-for="g in masters.item_groups" :key="g">{{ g }}</option></select></div>
            <div><label class="label">Default UOM for import</label><select v-model="form.import_default_uom" class="input"><option value="">—</option><option v-for="u in masters.uoms" :key="u">{{ u }}</option></select></div>
          </div>
        </div>
      </div>
    </div>

    <div v-if="dirty && tab !== 'users'" class="sticky bottom-4 z-10 mt-4 flex items-center justify-between rounded-xl bg-slate-900 px-4 py-3 text-white shadow-lg">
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
.set-nav { display: flex; width: 100%; align-items: center; gap: .6rem; border-radius: .6rem; padding: .5rem .75rem; text-align: left; font-size: .875rem; font-weight: 500; color: #475569; transition: background .15s, color .15s; }
.set-nav:hover { background: #f1f5f9; color: #0f172a; }
.set-nav-on, .set-nav-on:hover { background: var(--color-brand-50); color: var(--color-brand-700); box-shadow: inset 3px 0 0 var(--color-brand-600); }
</style>
