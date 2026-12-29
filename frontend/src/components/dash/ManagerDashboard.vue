<script setup>
import { computed, onActivated, onMounted, ref, watch } from 'vue'
import { api } from '@/api'
import { useSession } from '@/stores/session'
import { money, qty, today, fmtDate } from '@/utils/format'
import TrendChart from '@/components/TrendChart.vue'
import KpiCard from './KpiCard.vue'
import Panel from './Panel.vue'
import BarList from './BarList.vue'
import DateRange from './DateRange.vue'
import {
  CircleDollarSign, ReceiptText, Truck, PackageX, Clock, Scale, ShieldCheck, ArrowRight, RefreshCw, AlertTriangle, CheckCircle2, Users,
} from 'lucide-vue-next'

const s = useSession()
const from = ref(today())
const to = ref(today())
const d = ref(null)
const ops = ref(null)
const loading = ref(true)
const error = ref('')

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [a, b] = await Promise.all([
      api.dashboard({ profile: s.profileName, from_date: from.value, to_date: to.value }),
      api.managerOverview(s.profileName),
    ])
    d.value = a
    ops.value = b
  } catch (e) { error.value = e.message } finally { loading.value = false }
}
onMounted(load)
onActivated(() => d.value && load())
watch([from, to], load)

const pct = (a, b) => (b ? Math.round(((a - b) / Math.abs(b)) * 1000) / 10 : null)
const salesTrend = computed(() => d.value && pct(d.value.sales_total, d.value.prev.sales_total))
const billsTrend = computed(() => d.value && pct(d.value.invoices, d.value.prev.invoices))
const diffTotal = computed(() => (ops.value?.cash_differences || []).reduce((t, r) => t + Number(r.difference || 0), 0))
const rangeLabel = computed(() => (from.value === to.value ? (from.value === today() ? 'Today' : fmtDate(from.value)) : `${fmtDate(from.value)} – ${fmtDate(to.value)}`))
const since = (v) => new Date(v.replace(' ', 'T')).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h1 class="page-title">Store overview</h1>
        <p class="page-sub">{{ rangeLabel }} · {{ s.profile.company_name }}</p>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <DateRange v-model:from="from" v-model:to="to" />
        <button class="btn-secondary h-9" title="Refresh" :disabled="loading" @click="load"><RefreshCw class="h-4 w-4" :class="loading && 'animate-spin'" /></button>
      </div>
    </div>

    <div v-if="error" class="card flex items-center gap-3 p-4 text-sm text-rose-700"><AlertTriangle class="h-5 w-5" />{{ error }}<button class="btn-secondary ml-auto" @click="load">Try again</button></div>

    <div class="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
      <KpiCard label="Sales" :value="money(d?.sales_total)" :trend="salesTrend" :sub="d ? `Prev. ${money(d.prev.sales_total)}` : ''" :icon="CircleDollarSign" tone="brand" to="/reports" />
      <KpiCard label="Bills" :value="d?.invoices ?? '–'" :trend="billsTrend" :sub="d?.invoices ? `Avg ${money(d.avg_bill)}` : ''" :icon="ReceiptText" tone="sky" to="/invoices" />
      <KpiCard label="Purchases" :value="money(d?.purchases_total)" :sub="d ? `${d.purchase_bills} bill${d.purchase_bills === 1 ? '' : 's'}` : ''" :icon="Truck" tone="violet" to="/purchase" />
      <KpiCard label="Low stock" :value="ops?.low_stock_count ?? '–'" sub="At or below the low-stock level" :icon="PackageX" tone="amber" :alert="ops?.low_stock_count > 0" to="/stock" />
      <KpiCard label="Open shifts" :value="ops?.open_shifts.length ?? '–'" :sub="ops?.open_shifts.some((x) => x.old) ? 'One is from an earlier day' : 'Counters in use now'" :icon="Clock" tone="emerald" :alert="ops?.open_shifts.some((x) => x.old)" to="/shift" />
      <KpiCard label="Cash differences" :value="money(diffTotal)" :sub="ops ? `${ops.cash_differences.length} closing${ops.cash_differences.length === 1 ? '' : 's'}, last 30 days` : ''" :icon="Scale" tone="rose" :alert="!!ops?.cash_differences.length" />
    </div>

    <div class="grid gap-4 xl:grid-cols-3">
      <Panel title="Sales trend" :sub="rangeLabel" class="xl:col-span-2" :loading="loading && !d" :empty="!!d && !d.invoices" empty-text="No sales in this period">
        <TrendChart :series="d?.series || []" :show-profit="false" :profit-hint="false" />
      </Panel>
      <Panel title="Pending approvals" sub="Discounts and returns above the limit">
        <div class="flex flex-col items-center gap-2 py-6 text-center text-sm text-slate-500">
          <span class="flex h-11 w-11 items-center justify-center rounded-full bg-emerald-50 text-emerald-600"><ShieldCheck class="h-5 w-5" /></span>
          <span class="font-medium text-slate-700">Nothing waiting</span>
          <span class="text-xs">Requests from cashiers will show here.</span>
        </div>
      </Panel>
    </div>

    <div class="grid gap-4 lg:grid-cols-2 xl:grid-cols-3">
      <Panel title="Open shifts" flush :loading="loading && !ops" :empty="!!ops && !ops.open_shifts.length" empty-text="No shift is open" :empty-icon="Clock">
        <ul class="divide-y divide-slate-100">
          <li v-for="r in ops?.open_shifts" :key="r.name" class="flex items-center gap-3 px-5 py-3">
            <span class="flex h-9 w-9 items-center justify-center rounded-full bg-brand-50 text-xs font-semibold text-brand-700">{{ r.user_name.slice(0, 2).toUpperCase() }}</span>
            <div class="min-w-0 flex-1">
              <div class="truncate text-sm font-medium text-slate-900">{{ r.user_name }}</div>
              <div class="truncate text-xs text-slate-500">{{ r.pos_profile }} · since {{ since(r.period_start_date) }}</div>
            </div>
            <div class="text-right">
              <div class="tabular text-sm font-semibold">{{ money(r.sales) }}</div>
              <span v-if="r.old" class="badge bg-amber-50 text-amber-700">Not closed</span>
            </div>
          </li>
        </ul>
      </Panel>
      <Panel title="Cash differences" sub="Closings that did not match, last 30 days" flush :loading="loading && !ops" :empty="!!ops && !ops.cash_differences.length" empty-text="Every closing matched" :empty-icon="CheckCircle2">
        <ul class="divide-y divide-slate-100">
          <li v-for="r in ops?.cash_differences" :key="r.name" class="flex items-center gap-3 px-5 py-3">
            <div class="min-w-0 flex-1">
              <div class="truncate text-sm font-medium text-slate-900">{{ r.user_name }} · {{ r.pos_profile }}</div>
              <div class="truncate text-xs text-slate-500">{{ fmtDate(r.period_end_date) }} · expected {{ money(r.expected) }}</div>
            </div>
            <span class="tabular text-sm font-semibold" :class="r.difference < 0 ? 'text-rose-600' : 'text-emerald-600'">{{ r.difference > 0 ? '+' : '' }}{{ money(r.difference) }}</span>
          </li>
        </ul>
      </Panel>
      <Panel title="Low stock" flush :loading="loading && !ops" :empty="!!ops && !ops.low_stock.length" empty-text="Stock is fine" :empty-icon="CheckCircle2">
        <template #actions><RouterLink to="/purchase" class="btn-ghost px-2 py-1 text-xs">Reorder <ArrowRight class="h-3.5 w-3.5" /></RouterLink></template>
        <ul class="divide-y divide-slate-100">
          <li v-for="r in ops?.low_stock" :key="r.item_code" class="flex items-center gap-3 px-5 py-2.5">
            <span class="min-w-0 flex-1 truncate text-sm text-slate-700">{{ r.item_name }}</span>
            <span class="badge" :class="r.actual_qty <= 0 ? 'bg-rose-50 text-rose-700' : 'bg-amber-50 text-amber-700'">{{ r.actual_qty <= 0 ? 'Out' : qty(r.actual_qty) + ' left' }}</span>
          </li>
        </ul>
      </Panel>
    </div>

    <div class="grid gap-4 lg:grid-cols-3">
      <Panel title="Top items" :loading="loading && !d" :empty="!!d && !d.top_items.length" empty-text="No sales in this period">
        <BarList :rows="(d?.top_items || []).slice(0, 6).map((r) => ({ label: r.item_name, value: r.amount, sub: `× ${qty(r.qty)}` }))" :format="money" />
      </Panel>
      <Panel title="Payment modes" :loading="loading && !d" :empty="!!d && !d.by_mode.length" empty-text="No payments in this period">
        <BarList :rows="(d?.by_mode || []).map((r) => ({ label: r.mode_of_payment, value: r.amount }))" :format="money" color="bg-sky-500" />
      </Panel>
      <Panel title="Sales by cashier" :loading="loading && !d" :empty="!!d && !d.by_cashier.length" empty-text="No sales in this period" :empty-icon="Users">
        <BarList :rows="(d?.by_cashier || []).map((r) => ({ label: r.name, value: r.amount, sub: `${r.invoices} bills` }))" :format="money" color="bg-violet-500" />
      </Panel>
    </div>
  </div>
</template>
