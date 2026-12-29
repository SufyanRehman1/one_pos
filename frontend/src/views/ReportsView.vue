<script setup>
import CostEye from '@/components/CostEye.vue'
import { ui } from '@/stores/ui'
import { ref, computed, onMounted, watch } from 'vue'
import { api } from '@/api'
import { useSession } from '@/stores/session'
import { money, qty, fmtDate, today, daysAgo, iso, downloadCSV } from '@/utils/format'
import { toastError } from '@/stores/toast'
import TrendChart from '@/components/TrendChart.vue'
import { Loader2, Download, TrendingUp, Receipt, ShoppingBag, Wallet, Boxes, HandCoins, Landmark, Undo2, Banknote, PiggyBank } from 'lucide-vue-next'

const s = useSession()
const tab = ref('overview')
const from = ref(daysAgo(29))
const to = ref(today())
const onlyThisPos = ref(false)
const loading = ref(false)
const d = ref(null)
const table = ref([])

const presets = [
  { label: 'Today', f: () => [today(), today()] },
  { label: '7 days', f: () => [daysAgo(6), today()] },
  { label: '30 days', f: () => [daysAgo(29), today()] },
  { label: 'This month', f: () => { const n = new Date(); return [iso(new Date(n.getFullYear(), n.getMonth(), 1)), today()] } },
]
function preset(p) { [from.value, to.value] = p.f() }

const columns = {
  sales: [
    { key: 'item_name', label: 'Item' }, { key: 'item_group', label: 'Group' }, { key: 'qty', label: 'Qty', num: 'qty' },
    { key: 'amount', label: 'Sales', num: 'money' }, { key: 'cost', label: 'Cost', num: 'money', secret: 1 }, { key: 'profit', label: 'Profit', num: 'money', secret: 1 }, { key: 'margin_percent', label: 'Margin %', secret: 1 },
  ],
  purchases: [
    { key: 'item_name', label: 'Item' }, { key: 'qty', label: 'Qty', num: 'qty' }, { key: 'uom', label: 'UOM' },
    { key: 'avg_rate', label: 'Avg rate', num: 'money', secret: 1 }, { key: 'amount', label: 'Amount', num: 'money', secret: 1 },
  ],
  dues: [
    { key: 'customer_name', label: 'Customer' }, { key: 'invoices', label: 'Invoices' }, { key: 'oldest', label: 'Oldest bill', date: true },
    { key: 'outstanding', label: 'Outstanding', num: 'money' },
  ],
  low: [
    { key: 'item_name', label: 'Item' }, { key: 'warehouse', label: 'Warehouse' }, { key: 'actual_qty', label: 'In stock', num: 'qty' },
    { key: 'reorder_level', label: 'Reorder level', num: 'qty' }, { key: 'reorder_qty', label: 'Reorder qty', num: 'qty' },
  ],
}

async function load() {
  loading.value = true
  try {
    const a = { profile: s.profileName, from_date: from.value, to_date: to.value }
    if (tab.value === 'overview') d.value = await api.dashboard({ ...a, only_this_pos: onlyThisPos.value ? 1 : 0 })
    else if (tab.value === 'sales') table.value = await api.itemSales(a)
    else if (tab.value === 'purchases') table.value = await api.itemPurchases(a)
    else if (tab.value === 'dues') table.value = await api.customerDues(s.profileName)
    else if (tab.value === 'low') table.value = await api.lowStock({ profile: s.profileName, limit: 500 })
  } catch (e) { toastError(e) } finally { loading.value = false }
}
watch([from, to, onlyThisPos, tab], load)
onMounted(load)

const kpis = computed(() => d.value ? [
  { label: 'Sales', value: money(d.value.sales_total), sub: `${d.value.invoices} invoices`, icon: TrendingUp, color: 'text-brand-700 bg-brand-50' },
  { label: 'Gross profit', value: money(d.value.gross_profit), sub: `${d.value.margin_percent}% margin`, icon: Wallet, color: 'text-emerald-700 bg-emerald-50', secret: 1 },
  { label: 'Average bill', value: money(d.value.avg_bill), sub: 'per invoice', icon: Receipt, color: 'text-sky-700 bg-sky-50' },
  { label: 'Returns', value: money(d.value.returns), sub: 'credit notes', icon: Undo2, color: 'text-violet-700 bg-violet-50' },
  { label: 'Purchases', value: money(d.value.purchases_total), sub: `${d.value.purchase_bills} bills`, icon: ShoppingBag, color: 'text-orange-700 bg-orange-50', secret: 1 },
  { label: 'Stock value', value: money(d.value.stock_value), sub: 'all warehouses', icon: Boxes, color: 'text-slate-700 bg-slate-100', secret: 1 },
  { label: 'To receive', value: money(d.value.receivable), sub: 'customer credit', icon: HandCoins, color: 'text-amber-700 bg-amber-50' },
  { label: 'To pay', value: money(d.value.payable), sub: 'supplier dues', icon: Landmark, color: 'text-rose-700 bg-rose-50', secret: 1 },
  { label: 'Expenses', value: money(d.value.expenses), sub: 'petty cash', icon: Banknote, color: 'text-orange-700 bg-orange-50' },
  { label: 'Net profit', value: money(d.value.net_profit), sub: 'gross profit − expenses', icon: PiggyBank, color: d.value.net_profit < 0 ? 'text-rose-700 bg-rose-50' : 'text-emerald-700 bg-emerald-50', secret: 1 },
] : [])
const modeTotal = computed(() => (d.value?.by_mode || []).reduce((a, m) => a + Number(m.amount), 0) || 1)

function fmt(r, c) {
  const v = r[c.key]
  if (c.num === 'money') return money(v)
  if (c.num === 'qty') return qty(v)
  if (c.date) return fmtDate(v)
  return v
}
function exportCSV() {
  downloadCSV(`${tab.value}-${from.value}-to-${to.value}.csv`, table.value, columns[tab.value])
}
const tableTotal = computed(() => {
  const cols = columns[tab.value] || []
  return Object.fromEntries(cols.filter((c) => c.num === 'money').map((c) => [c.key, table.value.reduce((a, r) => a + Number(r[c.key] || 0), 0)]))
})
</script>

<template>
  <div class="page-wrap">
    <div class="mb-4 flex flex-wrap items-end justify-between gap-3">
      <div class="flex flex-wrap gap-1 rounded-xl bg-white p-1 ring-1 ring-slate-200">
        <button :class="tab === 'overview' ? 'tab-active' : 'tab'" @click="tab = 'overview'">Overview</button>
        <button :class="tab === 'sales' ? 'tab-active' : 'tab'" @click="tab = 'sales'">Item-wise sales</button>
        <button :class="tab === 'purchases' ? 'tab-active' : 'tab'" @click="tab = 'purchases'">Item-wise purchases</button>
        <button :class="tab === 'dues' ? 'tab-active' : 'tab'" @click="tab = 'dues'">Customer dues</button>
        <button :class="tab === 'low' ? 'tab-active' : 'tab'" @click="tab = 'low'">Reorder list</button>
      </div>
      <div v-if="tab !== 'dues' && tab !== 'low'" class="flex flex-wrap items-end gap-2">
        <button v-for="p in presets" :key="p.label" class="btn-ghost py-1.5" @click="preset(p)">{{ p.label }}</button>
        <input v-model="from" type="date" class="input w-40" />
        <input v-model="to" type="date" class="input w-40" />
      </div>
    </div>

    <div v-if="loading && !d && tab === 'overview'" class="flex justify-center p-10"><Loader2 class="h-6 w-6 animate-spin text-slate-400" /></div>

    <!-- OVERVIEW -->
    <template v-if="tab === 'overview' && d">
      <div class="mb-3 flex items-center justify-between gap-3">
        <label class="flex items-center gap-2 text-sm text-slate-600"><input v-model="onlyThisPos" type="checkbox" /> Only this counter ({{ s.profile.name }})</label>
        <CostEye label />
      </div>
      <div class="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-5">
        <div v-for="k in kpis" :key="k.label" class="card flex items-start gap-3 p-4">
          <div class="rounded-lg p-2" :class="k.color"><component :is="k.icon" class="h-5 w-5" /></div>
          <div class="min-w-0">
            <div class="text-xs text-slate-500">{{ k.label }}</div>
            <button v-if="k.secret && !ui.showCost" type="button" class="cost-dots text-xl" title="Hidden · click to show" @click="ui.showCost = true">••••</button>
            <div v-else class="truncate text-xl font-bold text-slate-900">{{ k.value }}</div>
            <div class="text-xs text-slate-400">{{ k.secret && !ui.showCost ? 'hidden' : k.sub }}</div>
          </div>
        </div>
      </div>

      <div class="mb-4 grid gap-4 xl:grid-cols-3">
        <div class="card p-4 xl:col-span-2">
          <h3 class="mb-2 font-semibold">Daily sales &amp; profit</h3>
          <TrendChart :series="d.series" :show-profit="ui.showCost" />
        </div>
        <div class="card p-4">
          <h3 class="mb-3 font-semibold">Collections by payment mode</h3>
          <div v-for="m in d.by_mode" :key="m.mode_of_payment" class="mb-3">
            <div class="mb-1 flex justify-between text-sm"><span>{{ m.mode_of_payment }}</span><span class="font-medium">{{ money(m.amount) }}</span></div>
            <div class="h-2 rounded-full bg-slate-100"><div class="h-2 rounded-full bg-brand-500" :style="{ width: (m.amount / modeTotal) * 100 + '%' }" /></div>
          </div>
          <p v-if="!d.by_mode.length" class="text-sm text-slate-400">No collections</p>
          <h3 class="mb-2 mt-5 font-semibold">Sales by cashier</h3>
          <div v-for="c in d.by_cashier" :key="c.user" class="flex justify-between border-t border-slate-100 py-1.5 text-sm">
            <span>{{ c.name }} <span class="text-slate-400">({{ c.invoices }})</span></span><span class="font-medium">{{ money(c.amount) }}</span>
          </div>
        </div>
      </div>

      <div class="grid gap-4 xl:grid-cols-2">
        <div class="card overflow-x-auto">
          <h3 class="px-4 pt-4 font-semibold">Top selling items</h3>
          <table class="table mt-2">
            <thead><tr><th>#</th><th>Item</th><th class="text-right">Qty</th><th class="text-right">Sales</th></tr></thead>
            <tbody>
              <tr v-for="(r, i) in d.top_items" :key="r.item_code"><td class="text-slate-400">{{ i + 1 }}</td><td>{{ r.item_name }}</td><td class="text-right">{{ qty(r.qty) }}</td><td class="text-right font-medium">{{ money(r.amount) }}</td></tr>
              <tr v-if="!d.top_items.length"><td colspan="4" class="py-6 text-center text-slate-400">No sales</td></tr>
            </tbody>
          </table>
        </div>
        <div class="card overflow-x-auto">
          <h3 class="px-4 pt-4 font-semibold">Low stock ({{ s.profile.warehouse }})</h3>
          <table class="table mt-2">
            <thead><tr><th>Item</th><th class="text-right">In stock</th><th class="text-right">Reorder level</th></tr></thead>
            <tbody>
              <tr v-for="r in d.low_stock" :key="r.item_code"><td>{{ r.item_name }}</td><td class="text-right font-medium" :class="r.actual_qty <= 0 ? 'text-rose-600' : 'text-amber-600'">{{ qty(r.actual_qty) }} {{ r.stock_uom }}</td><td class="text-right">{{ qty(r.reorder_level) }}</td></tr>
              <tr v-if="!d.low_stock.length"><td colspan="3" class="py-6 text-center text-slate-400">All good 👍</td></tr>
            </tbody>
          </table>
        </div>
      </div>
    </template>

    <!-- TABLE REPORTS -->
    <div v-if="tab !== 'overview'" class="card overflow-x-auto">
      <div class="flex items-center justify-between px-4 pt-3">
        <span class="text-sm text-slate-500">{{ table.length }} rows</span>
        <button class="btn-secondary py-1.5" :disabled="!table.length" @click="exportCSV"><Download class="h-4 w-4" /> CSV</button>
      </div>
      <table class="table mt-2">
        <thead><tr><th v-for="c in columns[tab]" :key="c.key" class="whitespace-nowrap" :class="c.num || c.secret ? 'text-right' : ''">{{ c.label }}<CostEye v-if="c.secret && (c.key === 'cost' || c.key === 'avg_rate')" /></th></tr></thead>
        <tbody>
          <tr v-for="(r, i) in table" :key="i">
            <td v-for="c in columns[tab]" :key="c.key" :class="[c.num || c.secret ? 'text-right' : '', c.key === 'profit' && r.profit < 0 ? 'text-rose-600' : '']">
              <button v-if="c.secret && !ui.showCost" type="button" class="cost-dots" title="Hidden · click to show" @click="ui.showCost = true">••••</button>
              <template v-else>{{ fmt(r, c) }}</template>
            </td>
          </tr>
          <tr v-if="!table.length && !loading"><td :colspan="columns[tab].length" class="py-10 text-center text-slate-400">No data</td></tr>
        </tbody>
        <tfoot v-if="table.length && Object.keys(tableTotal).length">
          <tr class="font-semibold"><td v-for="c in columns[tab]" :key="c.key" class="border-t border-slate-200 px-3 py-2" :class="c.num ? 'text-right' : ''">{{ c.key in tableTotal ? (c.secret && !ui.showCost ? '••••' : money(tableTotal[c.key])) : '' }}</td></tr>
        </tfoot>
      </table>
      <div v-if="loading" class="flex justify-center p-4"><Loader2 class="h-5 w-5 animate-spin text-slate-400" /></div>
    </div>
  </div>
</template>
