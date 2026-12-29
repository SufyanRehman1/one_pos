<script setup>
// Bulk create / update items from an Excel (.xlsx) or CSV file.
import Cost from '@/components/Cost.vue'
import { ref, computed } from 'vue'
import { useRouter } from 'vue-router'
import { readSheet } from 'read-excel-file/universal'
import writeExcelFile from 'write-excel-file/browser'
import { api } from '@/api'
import { useSession } from '@/stores/session'
import { money, downloadCSV } from '@/utils/format'
import { toast, toastError } from '@/stores/toast'
import { FileSpreadsheet, Download, Upload, Loader2, CheckCircle2, ArrowLeft } from 'lucide-vue-next'

const s = useSession()
const router = useRouter()

const COLUMNS = [
  { key: 'item_name', label: 'Item Name', required: true, aliases: ['name', 'item', 'product', 'product name', 'description'] },
  { key: 'item_code', label: 'Item Code', aliases: ['code', 'sku'] },
  { key: 'barcode', label: 'Barcode', aliases: ['ean', 'upc', 'bar code'] },
  { key: 'item_group', label: 'Item Group', aliases: ['group', 'category'] },
  { key: 'stock_uom', label: 'UOM', aliases: ['unit', 'stock uom', 'uom'] },
  { key: 'buying_rate', label: 'Buying Price', aliases: ['cost', 'purchase price', 'buying rate', 'buying'] },
  { key: 'selling_rate', label: 'Selling Price', aliases: ['price', 'sale price', 'selling rate', 'mrp', 'retail price', 'selling'] },
  { key: 'opening_qty', label: 'Opening Qty', aliases: ['qty', 'stock', 'quantity', 'opening stock', 'opening qty'] },
]
const norm = (h) => String(h || '').toLowerCase().replace(/[_\-.]/g, ' ').replace(/\s+/g, ' ').trim()

const fileName = ref('')
const rows = ref([]) // parsed objects with row numbers
const mapping = ref({}) // key -> column index
const headers = ref([])
const updateExisting = ref(true)
const checking = ref(false)
const importing = ref(false)
const progress = ref(0)
const results = ref(null) // row -> {status, message, item_code}
const done = ref(false)
const fileInput = ref(null)

async function downloadTemplate() {
  const head = COLUMNS.map((c) => ({ value: c.label, fontWeight: 'bold' }))
  const ex1 = ['Olpers Milk 1L', '', '8964000000011', 'Dairy', 'Nos', 280, 320, 24]
  const ex2 = ['Surf Excel 1kg', 'SURF-1KG', '8964000000028', 'Household', 'Nos', 520, 600, 10]
  const toRow = (r) => r.map((v) => ({ value: v === '' ? null : v, type: typeof v === 'number' ? Number : String }))
  const blob = await writeExcelFile([head, toRow(ex1), toRow(ex2)], { columns: COLUMNS.map(() => ({ width: 18 })) }).toBlob()
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = 'one-pos-items-template.xlsx'
  a.click()
  URL.revokeObjectURL(a.href)
}

function parseCSV(text) {
  const out = []
  let row = [], cell = '', q = false
  for (let i = 0; i < text.length; i++) {
    const c = text[i]
    if (q) {
      if (c === '"' && text[i + 1] === '"') { cell += '"'; i++ } else if (c === '"') q = false
      else cell += c
    } else if (c === '"') q = true
    else if (c === ',') { row.push(cell); cell = '' }
    else if (c === '\n' || c === '\r') {
      if (c === '\r' && text[i + 1] === '\n') i++
      row.push(cell); out.push(row); row = []; cell = ''
    } else cell += c
  }
  if (cell !== '' || row.length) { row.push(cell); out.push(row) }
  return out
}

async function onFile(e) {
  const f = e.target.files?.[0]
  e.target.value = ''
  if (!f) return
  results.value = null
  done.value = false
  try {
    let data
    if (/\.csv$/i.test(f.name)) data = parseCSV((await f.text()).replace(/^﻿/, ''))
    else if (/\.xlsx$/i.test(f.name)) data = await readSheet(f)
    else return toast('Use an .xlsx or .csv file (old .xls is not supported: save it as .xlsx)', 'error')
    data = data.filter((r) => r.some((v) => v !== null && v !== ''))
    if (data.length < 2) return toast('The file has no data rows', 'error')
    headers.value = data[0].map((h) => String(h ?? ''))
    const m = {}
    headers.value.forEach((h, i) => {
      const n = norm(h)
      const col = COLUMNS.find((c) => norm(c.label) === n || norm(c.key) === n || c.aliases.includes(n))
      if (col && m[col.key] === undefined) m[col.key] = i
    })
    mapping.value = m
    rows.value = data.slice(1).map((r, i) => ({ row: i + 2, cells: r }))
    fileName.value = f.name
    if (m.item_name === undefined) toast('Could not find the "Item Name" column, pick it below', 'info')
    else check()
  } catch (err) { toastError(err) }
}

const objects = computed(() => rows.value.map((r) => {
  const o = { row: r.row }
  for (const c of COLUMNS) {
    const idx = mapping.value[c.key]
    let v = idx === undefined || idx === '' ? null : r.cells[idx]
    if (v instanceof Date) v = v.toISOString().slice(0, 10)
    if (typeof v === 'string') v = v.trim()
    o[c.key] = v === '' ? null : v
  }
  if (!o.item_group && s.settings.import_default_item_group) o.item_group = s.settings.import_default_item_group
  if (!o.stock_uom && s.settings.import_default_uom) o.stock_uom = s.settings.import_default_uom
  return o
}))

async function runChunks(dry) {
  const all = objects.value
  const out = {}
  const size = 200
  progress.value = 0
  for (let i = 0; i < all.length; i += size) {
    const res = await api.importItems({ profile: s.profileName, rows: all.slice(i, i + size), update_existing: updateExisting.value ? 1 : 0, dry_run: dry ? 1 : 0 })
    for (const r of res) out[r.row] = r
    progress.value = Math.min(100, Math.round(((i + size) / all.length) * 100))
  }
  return out
}
async function check() {
  if (mapping.value.item_name === undefined) return toast('Select the Item Name column first', 'error')
  checking.value = true
  try { results.value = await runChunks(true) } catch (e) { toastError(e) } finally { checking.value = false }
}
async function doImport() {
  importing.value = true
  try {
    results.value = await runChunks(false)
    done.value = true
    const c = counts.value
    toast(`Import finished: ${c.created} created, ${c.updated} updated${c.error ? `, ${c.error} errors` : ''}`, c.error ? 'info' : 'success', 6000)
  } catch (e) { toastError(e) } finally { importing.value = false }
}

const counts = computed(() => {
  const c = { new: 0, update: 0, created: 0, updated: 0, skipped: 0, error: 0 }
  for (const r of Object.values(results.value || {})) c[r.status] = (c[r.status] || 0) + 1
  return c
})
const badge = {
  new: 'bg-emerald-100 text-emerald-700', created: 'bg-emerald-100 text-emerald-700',
  update: 'bg-sky-100 text-sky-700', updated: 'bg-sky-100 text-sky-700',
  skipped: 'bg-slate-100 text-slate-600', error: 'bg-rose-100 text-rose-700',
}
function errorsCSV() {
  const errs = Object.values(results.value || {}).filter((r) => r.status === 'error')
  downloadCSV('import-errors.csv', errs, [{ key: 'row', label: 'Row' }, { key: 'item_name', label: 'Item Name' }, { key: 'message', label: 'Error' }])
}
</script>

<template>
  <div class="mx-auto max-w-6xl space-y-4 p-4 sm:p-5 lg:p-6">
    <button class="btn-ghost -ml-2" @click="router.push('/items')"><ArrowLeft class="h-4 w-4" /> Items</button>

    <div class="card flex flex-wrap items-center justify-between gap-4 p-5">
      <div class="flex items-center gap-3">
        <FileSpreadsheet class="h-10 w-10 text-emerald-600" />
        <div>
          <h2 class="text-lg font-semibold">Import items from Excel</h2>
          <p class="text-sm text-slate-500">Columns: Item Name (required), Item Code, Barcode, Item Group, UOM, Buying Price, Selling Price, Opening Qty.
            Existing items are matched by item code or barcode.</p>
        </div>
      </div>
      <div class="flex gap-2">
        <button class="btn-secondary" @click="downloadTemplate"><Download class="h-4 w-4" /> Template</button>
        <button class="btn-primary" @click="fileInput.click()"><Upload class="h-4 w-4" /> Choose file</button>
        <input ref="fileInput" type="file" accept=".xlsx,.csv" class="hidden" @change="onFile" />
      </div>
    </div>

    <template v-if="rows.length">
      <div class="card p-5">
        <div class="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h3 class="font-semibold">{{ fileName }} · {{ rows.length }} rows</h3>
          <label class="flex items-center gap-2 text-sm"><input v-model="updateExisting" type="checkbox" @change="check" /> Update items that already exist</label>
        </div>
        <div class="grid gap-3 sm:grid-cols-4">
          <div v-for="c in COLUMNS" :key="c.key">
            <label class="label">{{ c.label }}{{ c.required ? ' *' : '' }}</label>
            <select v-model="mapping[c.key]" class="input py-1.5" @change="check">
              <option :value="undefined">— not in file —</option>
              <option v-for="(h, i) in headers" :key="i" :value="i">{{ h || `Column ${i + 1}` }}</option>
            </select>
          </div>
        </div>
      </div>

      <div class="card overflow-hidden">
        <div class="flex flex-wrap items-center gap-2 border-b border-slate-100 px-4 py-3 text-sm">
          <Loader2 v-if="checking || importing" class="h-4 w-4 animate-spin text-slate-400" />
          <span v-if="checking || importing">{{ importing ? 'Importing' : 'Checking' }}… {{ progress }}%</span>
          <template v-else-if="results">
            <span v-if="!done" class="badge bg-emerald-100 text-emerald-700">{{ counts.new }} new</span>
            <span v-if="!done" class="badge bg-sky-100 text-sky-700">{{ counts.update }} to update</span>
            <span v-if="done" class="badge bg-emerald-100 text-emerald-700">{{ counts.created }} created</span>
            <span v-if="done" class="badge bg-sky-100 text-sky-700">{{ counts.updated }} updated</span>
            <span v-if="counts.skipped" class="badge bg-slate-100 text-slate-600">{{ counts.skipped }} skipped</span>
            <span v-if="counts.error" class="badge bg-rose-100 text-rose-700">{{ counts.error }} error{{ counts.error === 1 ? '' : 's' }}</span>
            <button v-if="counts.error" class="btn-ghost py-1" @click="errorsCSV"><Download class="h-3.5 w-3.5" /> Errors CSV</button>
          </template>
          <div class="ml-auto flex gap-2">
            <button v-if="done" class="btn-secondary" @click="router.push('/items')"><CheckCircle2 class="h-4 w-4" /> Done</button>
            <button v-else class="btn-primary" :disabled="!results || checking || importing || !(counts.new + counts.update)" @click="doImport">
              Import {{ counts.new + counts.update }} item(s)
            </button>
          </div>
        </div>
        <div class="max-h-[55vh] overflow-auto">
          <table class="table">
            <thead class="sticky top-0"><tr><th>Row</th><th>Status</th><th v-for="c in COLUMNS" :key="c.key" :class="['buying_rate', 'selling_rate', 'opening_qty'].includes(c.key) ? 'text-right' : ''">{{ c.label }}</th></tr></thead>
            <tbody>
              <tr v-for="o in objects" :key="o.row">
                <td class="text-slate-400">{{ o.row }}</td>
                <td>
                  <span v-if="results?.[o.row]" class="badge" :class="badge[results[o.row].status]">{{ results[o.row].status }}</span>
                  <div v-if="results?.[o.row]?.message" class="max-w-56 whitespace-normal text-xs text-rose-600">{{ results[o.row].message }}</div>
                </td>
                <td class="font-medium">{{ o.item_name }}</td>
                <td>{{ o.item_code || results?.[o.row]?.item_code || '' }}</td>
                <td class="font-mono text-xs">{{ o.barcode }}</td>
                <td>{{ o.item_group }}</td>
                <td>{{ o.stock_uom }}</td>
                <td class="text-right"><Cost :value="o.buying_rate" empty="" /></td>
                <td class="text-right">{{ o.selling_rate != null ? money(o.selling_rate) : '' }}</td>
                <td class="text-right">{{ o.opening_qty ?? '' }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </template>
  </div>
</template>
