<script setup>
import { ref, onMounted, watch } from 'vue'
import { api } from '@/api'
import { useSession } from '@/stores/session'
import { money, qty, debounce, fmtDate, downloadCSV } from '@/utils/format'
import { toast, toastError } from '@/stores/toast'
import Modal from '@/components/Modal.vue'
import ItemSearch from '@/components/ItemSearch.vue'
import { Search, Loader2, History, Trash2, ClipboardCheck, ArrowLeftRight, Download, AlertTriangle } from 'lucide-vue-next'

const s = useSession()
const tab = ref('balance')
const warehouses = ref([])
const warehouse = ref(s.profile.warehouse)
const summary = ref(null)

// balance
const rows = ref([])
const loading = ref(false)
const q = ref('')
const lowOnly = ref(false)
const page = ref(0)
const PAGE = 100
const more = ref(false)

async function load(reset = true) {
  if (reset) page.value = 0
  loading.value = true
  try {
    const r = await api.stock({ profile: s.profileName, warehouse: warehouse.value, search: q.value, low_only: lowOnly.value ? 1 : 0, start: page.value * PAGE, page_length: PAGE })
    rows.value = reset ? r : rows.value.concat(r)
    more.value = r.length === PAGE
    if (s.isManager) summary.value = await api.stockSummary({ profile: s.profileName, warehouse: warehouse.value })
  } catch (e) { toastError(e) } finally { loading.value = false }
}
watch(q, debounce(() => load(), 300))
watch([warehouse, lowOnly], () => load())
onMounted(async () => {
  if (s.isManager) { try { warehouses.value = await api.warehouses(s.profileName) } catch (e) { toastError(e) } }
  load()
})

// history
const history = ref(null)
async function openHistory(r) {
  try { history.value = { item: r, rows: await api.itemHistory({ profile: s.profileName, item_code: r.item_code, warehouse: r.warehouse }) } } catch (e) { toastError(e) }
}

// adjust (stock count)
const adjust = ref({ warehouse: s.profile.warehouse, remarks: '', items: [] })
const busy = ref(false)
function addAdjust(it) {
  if (adjust.value.items.find((x) => x.item_code === it.item_code)) return
  adjust.value.items.push({ item_code: it.item_code, item_name: it.item_name, current: it.stock_qty, qty: '' })
  // stock_qty from list_items is company-wide; fetch exact warehouse qty
  api.stock({ profile: s.profileName, warehouse: adjust.value.warehouse, search: it.item_code, page_length: 5 }).then((r) => {
    const m = r.find((x) => x.item_code === it.item_code)
    const row = adjust.value.items.find((x) => x.item_code === it.item_code)
    if (row) row.current = m ? m.actual_qty : 0
  }).catch(() => {})
}
async function submitAdjust() {
  const items = adjust.value.items.filter((x) => x.qty !== '' && x.qty !== null)
  if (!items.length) return toast('Enter counted qty for at least one item', 'error')
  busy.value = true
  try {
    const r = await api.adjustStock(s.profileName, { warehouse: adjust.value.warehouse, remarks: adjust.value.remarks, items: items.map((x) => ({ item_code: x.item_code, qty: x.qty })) })
    toast(`Stock updated (${r.name})`)
    adjust.value = { warehouse: adjust.value.warehouse, remarks: '', items: [] }
    load()
  } catch (e) { toastError(e) } finally { busy.value = false }
}

// transfer
const transfer = ref({ from_warehouse: s.profile.warehouse, to_warehouse: '', remarks: '', items: [] })
function addTransfer(it) {
  const row = transfer.value.items.find((x) => x.item_code === it.item_code)
  if (row) row.qty = Number(row.qty) + 1
  else transfer.value.items.push({ item_code: it.item_code, item_name: it.item_name, qty: 1 })
}
async function submitTransfer() {
  busy.value = true
  try {
    const r = await api.transferStock(s.profileName, transfer.value)
    toast(`Transfer done (${r.name})`)
    transfer.value = { ...transfer.value, remarks: '', items: [] }
    load()
  } catch (e) { toastError(e) } finally { busy.value = false }
}
function exportCSV() {
  downloadCSV('stock.csv', rows.value, [
    { key: 'item_code', label: 'Item Code' }, { key: 'item_name', label: 'Item Name' }, { key: 'warehouse', label: 'Warehouse' },
    { key: 'actual_qty', label: 'Qty' }, { key: 'stock_uom', label: 'UOM' }, { key: 'valuation_rate', label: 'Rate' }, { key: 'stock_value', label: 'Value' },
  ])
}
</script>

<template>
  <div class="p-4">
    <div class="mb-4 flex flex-wrap items-center justify-between gap-3">
      <div v-if="s.isManager" class="flex gap-1 rounded-xl bg-white p-1 ring-1 ring-slate-200">
        <button :class="tab === 'balance' ? 'tab-active' : 'tab'" @click="tab = 'balance'">Stock balance</button>
        <button :class="tab === 'adjust' ? 'tab-active' : 'tab'" @click="tab = 'adjust'"><ClipboardCheck class="mr-1 inline h-4 w-4" />Stock count</button>
        <button :class="tab === 'transfer' ? 'tab-active' : 'tab'" @click="tab = 'transfer'"><ArrowLeftRight class="mr-1 inline h-4 w-4" />Transfer</button>
      </div>
      <div v-else class="text-sm text-slate-500">Warehouse: <b>{{ s.profile.warehouse }}</b></div>
    </div>

    <!-- BALANCE -->
    <template v-if="tab === 'balance'">
      <div v-if="summary" class="mb-4 grid grid-cols-2 gap-3 md:grid-cols-4">
        <div class="card p-4"><div class="text-xs text-slate-500">Items in stock</div><div class="text-2xl font-bold">{{ qty(summary.items) }}</div></div>
        <div class="card p-4"><div class="text-xs text-slate-500">Total qty</div><div class="text-2xl font-bold">{{ qty(summary.qty) }}</div></div>
        <div class="card p-4"><div class="text-xs text-slate-500">Stock value</div><div class="text-2xl font-bold">{{ money(summary.value) }}</div></div>
        <div class="card p-4"><div class="text-xs text-slate-500">Out of stock</div><div class="text-2xl font-bold text-rose-600">{{ qty(summary.out_of_stock) }}</div></div>
      </div>
      <div class="mb-3 flex flex-wrap items-center gap-3">
        <div class="relative min-w-60 flex-1">
          <Search class="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input v-model="q" class="input pl-9" placeholder="Search item" />
        </div>
        <select v-if="s.isManager" v-model="warehouse" class="input w-56"><option value="">All warehouses</option><option v-for="w in warehouses" :key="w">{{ w }}</option></select>
        <label class="flex items-center gap-2 text-sm text-slate-600"><input v-model="lowOnly" type="checkbox" /> Low / out of stock only</label>
        <button class="btn-secondary" @click="exportCSV"><Download class="h-4 w-4" /> CSV</button>
      </div>
      <div class="card overflow-x-auto">
        <table class="table">
          <thead><tr><th>Item</th><th>Warehouse</th><th class="text-right">In stock</th><th class="text-right">Ordered</th><th class="text-right">Reorder at</th><th v-if="s.isManager" class="text-right">Rate</th><th v-if="s.isManager" class="text-right">Value</th><th></th></tr></thead>
          <tbody>
            <tr v-for="r in rows" :key="r.item_code + r.warehouse">
              <td><div class="font-medium">{{ r.item_name }}</div><div class="text-xs text-slate-500">{{ r.item_code }}</div></td>
              <td class="text-slate-500">{{ r.warehouse }}</td>
              <td class="text-right font-semibold" :class="r.actual_qty <= 0 ? 'text-rose-600' : r.actual_qty <= r.reorder_level ? 'text-amber-600' : ''">
                <AlertTriangle v-if="r.actual_qty <= r.reorder_level" class="mr-1 inline h-3.5 w-3.5" />{{ qty(r.actual_qty) }} {{ r.stock_uom }}
              </td>
              <td class="text-right text-slate-500">{{ r.ordered_qty ? qty(r.ordered_qty) : '—' }}</td>
              <td class="text-right text-slate-500">{{ r.reorder_level ? qty(r.reorder_level) : '—' }}</td>
              <td v-if="s.isManager" class="text-right">{{ money(r.valuation_rate) }}</td>
              <td v-if="s.isManager" class="text-right">{{ money(r.stock_value) }}</td>
              <td class="text-right"><button v-if="s.isManager" class="btn-ghost p-1.5" title="History" @click="openHistory(r)"><History class="h-4 w-4" /></button></td>
            </tr>
            <tr v-if="!rows.length && !loading"><td colspan="8" class="py-10 text-center text-slate-400">Nothing to show</td></tr>
          </tbody>
        </table>
        <div v-if="loading" class="flex justify-center p-4"><Loader2 class="h-5 w-5 animate-spin text-slate-400" /></div>
        <div v-else-if="more" class="p-3 text-center"><button class="btn-secondary" @click="page++; load(false)">Load more</button></div>
      </div>
    </template>

    <!-- STOCK COUNT -->
    <div v-else-if="tab === 'adjust'" class="card p-5">
      <p class="mb-4 text-sm text-slate-600">Enter the <b>physically counted</b> quantity. ERPNext will post a Stock Reconciliation for the difference.</p>
      <div class="mb-4 grid gap-3 sm:grid-cols-3">
        <div><label class="label">Warehouse</label><select v-model="adjust.warehouse" class="input"><option v-for="w in warehouses" :key="w">{{ w }}</option></select></div>
        <div class="sm:col-span-2"><label class="label">Add item</label><ItemSearch @pick="addAdjust" /></div>
      </div>
      <table class="table mb-4">
        <thead><tr><th>Item</th><th class="text-right">System qty</th><th class="w-40 text-right">Counted qty</th><th class="text-right">Difference</th><th></th></tr></thead>
        <tbody>
          <tr v-for="(r, i) in adjust.items" :key="r.item_code">
            <td><div class="font-medium">{{ r.item_name }}</div><div class="text-xs text-slate-500">{{ r.item_code }}</div></td>
            <td class="text-right">{{ qty(r.current) }}</td>
            <td><input v-model="r.qty" type="number" step="any" min="0" class="input py-1 text-right" /></td>
            <td class="text-right font-medium" :class="r.qty === '' ? 'text-slate-300' : r.qty - r.current < 0 ? 'text-rose-600' : 'text-emerald-600'">{{ r.qty === '' ? '—' : qty(r.qty - r.current) }}</td>
            <td class="text-right"><button class="btn-ghost p-1.5 text-rose-600" @click="adjust.items.splice(i, 1)"><Trash2 class="h-4 w-4" /></button></td>
          </tr>
          <tr v-if="!adjust.items.length"><td colspan="5" class="py-6 text-center text-slate-400">Search or scan items to count</td></tr>
        </tbody>
      </table>
      <div class="flex flex-wrap items-end gap-3">
        <div class="flex-1"><label class="label">Remarks</label><input v-model="adjust.remarks" class="input" placeholder="e.g. Monthly stock count" /></div>
        <button class="btn-primary" :disabled="busy || !adjust.items.length" @click="submitAdjust"><Loader2 v-if="busy" class="h-4 w-4 animate-spin" /> Update stock</button>
      </div>
    </div>

    <!-- TRANSFER -->
    <div v-else class="card p-5">
      <div class="mb-4 grid gap-3 sm:grid-cols-2">
        <div><label class="label">From warehouse</label><select v-model="transfer.from_warehouse" class="input"><option v-for="w in warehouses" :key="w">{{ w }}</option></select></div>
        <div><label class="label">To warehouse</label><select v-model="transfer.to_warehouse" class="input"><option value="" disabled>Select</option><option v-for="w in warehouses" :key="w" :disabled="w === transfer.from_warehouse">{{ w }}</option></select></div>
      </div>
      <div class="mb-3"><label class="label">Add item</label><ItemSearch @pick="addTransfer" /></div>
      <table class="table mb-4">
        <thead><tr><th>Item</th><th class="w-40 text-right">Qty</th><th></th></tr></thead>
        <tbody>
          <tr v-for="(r, i) in transfer.items" :key="r.item_code">
            <td><div class="font-medium">{{ r.item_name }}</div><div class="text-xs text-slate-500">{{ r.item_code }}</div></td>
            <td><input v-model.number="r.qty" type="number" step="any" min="0" class="input py-1 text-right" /></td>
            <td class="text-right"><button class="btn-ghost p-1.5 text-rose-600" @click="transfer.items.splice(i, 1)"><Trash2 class="h-4 w-4" /></button></td>
          </tr>
          <tr v-if="!transfer.items.length"><td colspan="3" class="py-6 text-center text-slate-400">Add items to transfer</td></tr>
        </tbody>
      </table>
      <div class="flex flex-wrap items-end gap-3">
        <div class="flex-1"><label class="label">Remarks</label><input v-model="transfer.remarks" class="input" /></div>
        <button class="btn-primary" :disabled="busy || !transfer.items.length || !transfer.to_warehouse" @click="submitTransfer"><Loader2 v-if="busy" class="h-4 w-4 animate-spin" /> Transfer stock</button>
      </div>
    </div>

    <Modal v-if="history" :title="`Stock history · ${history.item.item_name}`" size="lg" @close="history = null">
      <div class="max-h-[60vh] overflow-auto">
        <table class="table">
          <thead><tr><th>Date</th><th>Transaction</th><th class="text-right">In / Out</th><th class="text-right">Balance</th><th class="text-right">Rate</th></tr></thead>
          <tbody>
            <tr v-for="(h, i) in history.rows" :key="i">
              <td>{{ fmtDate(h.posting_date) }} <span class="text-slate-400">{{ String(h.posting_time).slice(0, 5) }}</span></td>
              <td><div>{{ h.voucher_type }}</div><div class="text-xs text-slate-500">{{ h.voucher_no }}</div></td>
              <td class="text-right font-medium" :class="h.actual_qty < 0 ? 'text-rose-600' : 'text-emerald-600'">{{ h.actual_qty > 0 ? '+' : '' }}{{ qty(h.actual_qty) }}</td>
              <td class="text-right">{{ qty(h.qty_after_transaction) }}</td>
              <td class="text-right">{{ money(h.valuation_rate) }}</td>
            </tr>
            <tr v-if="!history.rows.length"><td colspan="5" class="py-6 text-center text-slate-400">No movements</td></tr>
          </tbody>
        </table>
      </div>
    </Modal>
  </div>
</template>
