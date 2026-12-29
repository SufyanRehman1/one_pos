<script setup>
import Cost from '@/components/Cost.vue'
import CostEye from '@/components/CostEye.vue'
import { ref, onMounted, watch, computed } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '@/api'
import { useSession } from '@/stores/session'
import { money, qty, debounce, fmtDate, downloadCSV } from '@/utils/format'
import { toast, toastError } from '@/stores/toast'
import Modal from '@/components/Modal.vue'
import ItemSearch from '@/components/ItemSearch.vue'
import { Search, Loader2, History, Trash2, ClipboardCheck, ArrowLeftRight, Download, AlertTriangle, Package, Tag, Boxes, PackageX, TrendingDown, Wallet, ArrowUpDown } from 'lucide-vue-next'

const s = useSession()
const router = useRouter()
const tab = ref('balance')
const warehouses = ref([])
const warehouse = ref(s.profile.warehouse)
const summary = ref(null)

// balance
const rows = ref([])
const loading = ref(false)
const q = ref('')
const lowOnly = ref(false)
const status = ref('') // '' | in | low | out
const group = ref('')
const groups = ref([])
const sort = ref('qty_asc')
const SORTS = [
  { key: 'qty_asc', label: 'Lowest stock first' },
  { key: 'qty_desc', label: 'Highest stock first' },
  { key: 'name', label: 'Name A–Z' },
  { key: 'recent', label: 'Recently moved' },
  { key: 'value_desc', label: 'Highest value', manager: true },
]
const page = ref(0)
const PAGE = 100
const more = ref(false)

async function load(reset = true) {
  if (reset) page.value = 0
  loading.value = true
  try {
    const r = await api.stock({ profile: s.profileName, warehouse: warehouse.value, search: q.value, status: status.value, item_group: group.value, sort: sort.value, start: page.value * PAGE, page_length: PAGE })
    rows.value = reset ? r : rows.value.concat(r)
    more.value = r.length === PAGE
    if (reset) summary.value = await api.stockSummary({ profile: s.profileName, warehouse: warehouse.value })
  } catch (e) { toastError(e) } finally { loading.value = false }
}
watch(q, debounce(() => load(), 300))
watch([warehouse, status, group, sort], () => load())
onMounted(async () => {
  api.itemGroups(s.profileName).then((g) => (groups.value = g)).catch(() => {})
  if (canStock.value) { try { warehouses.value = await api.warehouses(s.profileName) } catch (e) { toastError(e) } }
  load()
})

function setStatus(v) { status.value = status.value === v ? '' : v }
function bar(r) {
  // how full the shelf is, compared with three times the re-order / low level
  const full = Math.max(Number(r.level || 0) * 3, 1)
  return Math.max(4, Math.min(100, (Number(r.actual_qty) / full) * 100))
}
function ago(d) {
  if (!d) return '—'
  const days = Math.round((new Date(new Date().toDateString()) - new Date(d + 'T00:00:00')) / 86400000)
  return days <= 0 ? 'Today' : days === 1 ? 'Yesterday' : days < 30 ? `${days} days ago` : fmtDate(d)
}
const STATUS = { in: { label: 'In stock', cls: 'bg-emerald-50 text-emerald-700', dot: 'bg-emerald-500' }, low: { label: 'Low', cls: 'bg-amber-50 text-amber-700', dot: 'bg-amber-500' }, out: { label: 'Out', cls: 'bg-rose-50 text-rose-700', dot: 'bg-rose-500' } }
const canStock = computed(() => s.isManager || s.features.includes('stock')) // count + transfer
const showWarehouse = computed(() => s.isManager && !warehouse.value)
function countItem(r) {
  tab.value = 'adjust'
  adjust.value.warehouse = r.warehouse
  addAdjust({ item_code: r.item_code, item_name: r.item_name + (r.variant_label ? ` (${r.variant_label})` : ''), stock_qty: r.actual_qty })
}
function labelItem(r) { router.push({ path: '/labels', query: { items: r.item_code } }) }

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
    { key: 'item_code', label: 'Item Code' }, { key: 'item_name', label: 'Item Name' }, { key: 'variant_label', label: 'Size / Colour' },
    { key: 'barcode', label: 'Barcode' }, { key: 'item_group', label: 'Group' }, { key: 'warehouse', label: 'Warehouse' },
    { key: 'actual_qty', label: 'Qty' }, { key: 'stock_uom', label: 'UOM' }, { key: 'status', label: 'Status' }, { key: 'reorder_level', label: 'Reorder at' },
    ...(s.seeCost ? [{ key: 'valuation_rate', label: 'Rate' }, { key: 'stock_value', label: 'Value' }] : []),
    { key: 'last_movement', label: 'Last movement' },
  ])
}
</script>

<template>
  <div class="page-wrap">
    <div class="mb-4 flex flex-wrap items-center justify-between gap-3">
      <div v-if="canStock" class="flex gap-1 rounded-xl bg-white p-1 ring-1 ring-slate-200">
        <button :class="tab === 'balance' ? 'tab-active' : 'tab'" @click="tab = 'balance'">Stock balance</button>
        <button :class="tab === 'adjust' ? 'tab-active' : 'tab'" @click="tab = 'adjust'"><ClipboardCheck class="mr-1 inline h-4 w-4" />Stock count</button>
        <button :class="tab === 'transfer' ? 'tab-active' : 'tab'" @click="tab = 'transfer'"><ArrowLeftRight class="mr-1 inline h-4 w-4" />Transfer</button>
      </div>
      <div v-else class="text-sm text-slate-500">Warehouse: <b>{{ s.profile.warehouse }}</b></div>
    </div>

    <!-- BALANCE -->
    <template v-if="tab === 'balance'">
      <div v-if="summary" class="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <button class="stat-card" :class="status === '' ? 'stat-active' : ''" @click="status = ''">
          <span class="stat-icon bg-brand-50 text-brand-700"><Boxes class="h-5 w-5" /></span>
          <span><span class="stat-label">All items</span><span class="stat-value">{{ qty(summary.items) }}</span><span class="stat-sub">{{ qty(summary.qty) }} pcs in total</span></span>
        </button>
        <button class="stat-card" :class="status === 'low' ? 'stat-active ring-amber-400' : ''" @click="setStatus('low')">
          <span class="stat-icon bg-amber-50 text-amber-600"><TrendingDown class="h-5 w-5" /></span>
          <span><span class="stat-label">Low stock</span><span class="stat-value text-amber-600">{{ qty(summary.low) }}</span><span class="stat-sub">reorder soon</span></span>
        </button>
        <button class="stat-card" :class="status === 'out' ? 'stat-active ring-rose-400' : ''" @click="setStatus('out')">
          <span class="stat-icon bg-rose-50 text-rose-600"><PackageX class="h-5 w-5" /></span>
          <span><span class="stat-label">Out of stock</span><span class="stat-value text-rose-600">{{ qty(summary.out_of_stock) }}</span><span class="stat-sub">0 or less left</span></span>
        </button>
        <div v-if="s.seeCost" class="stat-card cursor-default">
          <span class="stat-icon bg-slate-100 text-slate-600"><Wallet class="h-5 w-5" /></span>
          <span><span class="stat-label">Stock value <CostEye /></span><span class="stat-value"><Cost :value="summary.value" zero /></span><span class="stat-sub">at cost</span></span>
        </div>
        <button v-else class="stat-card" :class="status === 'in' ? 'stat-active ring-emerald-400' : ''" @click="setStatus('in')">
          <span class="stat-icon bg-emerald-50 text-emerald-600"><Package class="h-5 w-5" /></span>
          <span><span class="stat-label">In stock</span><span class="stat-value text-emerald-600">{{ qty(summary.in_stock) }}</span><span class="stat-sub">enough on the shelf</span></span>
        </button>
      </div>

      <div class="mb-3 flex flex-wrap items-center gap-2">
        <div class="relative min-w-60 flex-1">
          <Search class="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input v-model="q" class="input pl-9" placeholder="Search name, code or scan barcode" />
        </div>
        <select v-model="group" class="input w-44"><option value="">All groups</option><option v-for="g in groups" :key="g.name" :value="g.name">{{ g.name }}</option></select>
        <select v-if="s.isManager" v-model="warehouse" class="input w-48"><option value="">All warehouses</option><option v-for="w in warehouses" :key="w">{{ w }}</option></select>
        <div class="relative">
          <ArrowUpDown class="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <select v-model="sort" class="input w-48 pl-9"><option v-for="o in SORTS.filter((x) => !x.manager || s.isManager)" :key="o.key" :value="o.key">{{ o.label }}</option></select>
        </div>
        <button class="btn-secondary" @click="exportCSV"><Download class="h-4 w-4" /> CSV</button>
      </div>
      <div class="mb-3 flex flex-wrap gap-1.5">
        <button v-for="o in [{ k: '', l: 'All' }, { k: 'in', l: 'In stock' }, { k: 'low', l: 'Low' }, { k: 'out', l: 'Out of stock' }]" :key="o.k" class="chip" :class="status === o.k ? 'chip-active' : ''" @click="status = o.k">
          <span v-if="o.k" class="h-2 w-2 rounded-full" :class="STATUS[o.k].dot" />{{ o.l }}
        </button>
      </div>

      <div class="card overflow-x-auto">
        <table class="table">
          <thead><tr>
            <th>Item</th><th v-if="showWarehouse">Warehouse</th><th class="w-48">Stock</th>
            <th class="text-right">Ordered</th><th class="text-right">Reorder at</th>
            <th v-if="s.seeCost" class="text-right whitespace-nowrap">Rate <CostEye /></th><th v-if="s.seeCost" class="text-right">Value</th>
            <th class="whitespace-nowrap">Last movement</th><th></th>
          </tr></thead>
          <tbody>
            <tr v-for="r in rows" :key="r.item_code + r.warehouse">
              <td class="!whitespace-normal">
                <div class="flex items-center gap-3">
                  <span class="force-light flex h-10 w-10 shrink-0 items-center justify-center overflow-hidden rounded-lg bg-white ring-1 ring-slate-200">
                    <img v-if="r.image" :src="r.image" class="h-full w-full object-contain" alt="" loading="lazy" />
                    <Package v-else class="h-4 w-4 text-slate-300" />
                  </span>
                  <div class="min-w-0">
                    <div class="font-medium leading-tight">{{ r.item_name }}</div>
                    <div class="truncate text-xs text-slate-500">
                      <span v-if="r.variant_label" class="font-medium text-slate-600">{{ r.variant_label }} · </span>{{ r.item_group }} · <span class="font-mono">{{ r.barcode || r.item_code }}</span>
                    </div>
                  </div>
                </div>
              </td>
              <td v-if="showWarehouse" class="text-slate-500">{{ r.warehouse }}</td>
              <td>
                <div class="flex items-center justify-between gap-2">
                  <span class="text-[15px] font-semibold" :class="r.status === 'out' ? 'text-rose-600' : r.status === 'low' ? 'text-amber-600' : 'text-slate-900'">
                    {{ qty(r.actual_qty) }} <span class="text-xs font-normal text-slate-500">{{ r.stock_uom }}</span>
                  </span>
                  <span class="badge" :class="STATUS[r.status].cls"><AlertTriangle v-if="r.actual_qty < 0" class="mr-0.5 inline h-3 w-3" />{{ r.actual_qty < 0 ? 'Negative' : STATUS[r.status].label }}</span>
                </div>
                <div class="mt-1.5 h-1.5 overflow-hidden rounded-full bg-slate-100"><div class="h-full rounded-full" :class="STATUS[r.status].dot" :style="{ width: (r.status === 'out' ? 0 : bar(r)) + '%' }" /></div>
              </td>
              <td class="text-right text-slate-500">{{ r.ordered_qty ? qty(r.ordered_qty) : '—' }}</td>
              <td class="text-right text-slate-500">{{ r.reorder_level ? qty(r.reorder_level) : '—' }}</td>
              <td v-if="s.seeCost" class="text-right"><Cost :value="r.valuation_rate" /></td>
              <td v-if="s.seeCost" class="text-right"><Cost :value="r.stock_value" /></td>
              <td class="whitespace-nowrap text-slate-500">{{ ago(r.last_movement) }}</td>
              <td class="whitespace-nowrap text-right">
                <template v-if="canStock">
                  <button class="btn-ghost p-1.5" title="Stock history" @click="openHistory(r)"><History class="h-4 w-4" /></button>
                  <button class="btn-ghost p-1.5" title="Count / correct stock" @click="countItem(r)"><ClipboardCheck class="h-4 w-4" /></button>
                  <button v-if="s.canOpen({ roles: ['manager'], feature: 'labels' })" class="btn-ghost p-1.5" title="Print label" @click="labelItem(r)"><Tag class="h-4 w-4" /></button>
                </template>
              </td>
            </tr>
            <tr v-if="!rows.length && !loading"><td colspan="9" class="py-10 text-center text-slate-400">
              {{ status === 'out' ? 'Nothing is out of stock 👍' : status === 'low' ? 'No low stock items 👍' : 'Nothing to show' }}
            </td></tr>
          </tbody>
        </table>
        <div v-if="loading" class="flex justify-center p-4"><Loader2 class="h-5 w-5 animate-spin text-slate-400" /></div>
        <div v-else-if="more" class="p-3 text-center"><button class="btn-secondary" @click="page++; load(false)">Load more</button></div>
        <div v-else-if="rows.length" class="border-t border-slate-100 px-4 py-2 text-xs text-slate-400">{{ rows.length }} line(s)</div>
      </div>
    </template>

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
          <thead><tr><th>Date</th><th>Transaction</th><th class="text-right">In / Out</th><th class="text-right">Balance</th><th v-if="s.seeCost" class="text-right whitespace-nowrap">Rate <CostEye /></th></tr></thead>
          <tbody>
            <tr v-for="(h, i) in history.rows" :key="i">
              <td>{{ fmtDate(h.posting_date) }} <span class="text-slate-400">{{ String(h.posting_time).slice(0, 5) }}</span></td>
              <td><div>{{ h.voucher_type }}</div><div class="text-xs text-slate-500">{{ h.voucher_no }}</div></td>
              <td class="text-right font-medium" :class="h.actual_qty < 0 ? 'text-rose-600' : 'text-emerald-600'">{{ h.actual_qty > 0 ? '+' : '' }}{{ qty(h.actual_qty) }}</td>
              <td class="text-right">{{ qty(h.qty_after_transaction) }}</td>
              <td v-if="s.seeCost" class="text-right"><Cost :value="h.valuation_rate" /></td>
            </tr>
            <tr v-if="!history.rows.length"><td colspan="5" class="py-6 text-center text-slate-400">No movements</td></tr>
          </tbody>
        </table>
      </div>
    </Modal>
  </div>
</template>
