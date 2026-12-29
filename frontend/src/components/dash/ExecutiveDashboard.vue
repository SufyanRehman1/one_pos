<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { api } from '@/api'
import { useSession } from '@/stores/session'
import { money, qty, daysAgo, today, fmtDate } from '@/utils/format'
import TrendChart from '@/components/TrendChart.vue'
import KpiCard from './KpiCard.vue'
import Panel from './Panel.vue'
import BarList from './BarList.vue'
import DateRange from './DateRange.vue'
import {
  CircleDollarSign, PiggyBank, Wallet, Banknote, Boxes, HandCoins, Landmark, Truck, Store, ArrowRight, RefreshCw, AlertTriangle, Eye,
} from 'lucide-vue-next'

const s = useSession()
const from = ref(daysAgo(29))
const to = ref(today())
const d = ref(null)
const loading = ref(true)
const error = ref('')

async function load() {
  loading.value = true
  error.value = ''
  try { d.value = await api.dashboard({ profile: s.profileName, from_date: from.value, to_date: to.value }) } catch (e) { error.value = e.message } finally { loading.value = false }
}
onMounted(load)
watch([from, to], load)

const pct = (a, b) => (b ? Math.round(((a - b) / Math.abs(b)) * 1000) / 10 : null)
const rangeLabel = computed(() => (from.value === to.value ? fmtDate(from.value) : `${fmtDate(from.value)} – ${fmtDate(to.value)}`))
const counters = computed(() => d.value?.by_counter || [])
const counterTotal = computed(() => counters.value.reduce((t, r) => t + r.amount, 0))
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h1 class="page-title">Business overview</h1>
        <p class="page-sub flex items-center gap-1.5"><Eye class="h-3.5 w-3.5" />View only · {{ rangeLabel }}</p>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <DateRange v-model:from="from" v-model:to="to" />
        <button class="btn-secondary h-9" title="Refresh" :disabled="loading" @click="load"><RefreshCw class="h-4 w-4" :class="loading && 'animate-spin'" /></button>
      </div>
    </div>

    <div v-if="error" class="card flex items-center gap-3 p-4 text-sm text-rose-700"><AlertTriangle class="h-5 w-5" />{{ error }}<button class="btn-secondary ml-auto" @click="load">Try again</button></div>

    <div class="grid grid-cols-2 gap-3 md:grid-cols-4">
      <KpiCard label="Sales" :value="money(d?.sales_total)" :trend="d && pct(d.sales_total, d.prev.sales_total)" :sub="d ? `${d.invoices} bills · avg ${money(d.avg_bill)}` : ''" :icon="CircleDollarSign" tone="brand" />
      <KpiCard label="Gross profit" :value="money(d?.gross_profit)" :trend="d && pct(d.gross_profit, d.prev.gross_profit)" :sub="d ? `Margin ${d.margin_percent}%` : ''" :icon="PiggyBank" tone="emerald" />
      <KpiCard label="Expenses" :value="money(d?.expenses)" sub="Shop expenses (petty cash)" :icon="Banknote" tone="rose" />
      <KpiCard label="Net profit" :value="money(d?.net_profit)" sub="Gross profit − expenses" :icon="Wallet" tone="violet" />
      <KpiCard label="Stock value" :value="money(d?.stock_value)" sub="All warehouses, today" :icon="Boxes" tone="sky" />
      <KpiCard label="To receive" :value="money(d?.receivable)" sub="Customer credit (receivables)" :icon="HandCoins" tone="amber" />
      <KpiCard label="To pay" :value="money(d?.payable)" sub="Supplier bills (payables)" :icon="Landmark" tone="slate" />
      <KpiCard label="Purchases" :value="money(d?.purchases_total)" :sub="d ? `${d.purchase_bills} bills` : ''" :icon="Truck" tone="violet" />
    </div>

    <Panel title="Sales and profit trend" :sub="rangeLabel" :loading="loading && !d" :empty="!!d && !d.invoices" empty-text="No sales in this period">
      <TrendChart :series="d?.series || []" :show-profit="true" />
    </Panel>

    <div class="grid gap-4 lg:grid-cols-3">
      <Panel title="Top products" :loading="loading && !d" :empty="!!d && !d.top_items.length" empty-text="No sales in this period" class="lg:col-span-1">
        <BarList :rows="(d?.top_items || []).slice(0, 8).map((r) => ({ label: r.item_name, value: r.amount, sub: `× ${qty(r.qty)}` }))" :format="money" />
      </Panel>
      <Panel title="Counter comparison" sub="Sales and profit per counter (branch)" :loading="loading && !d" :empty="!!d && !counters.length" empty-text="No sales in this period" :empty-icon="Store" flush>
        <table class="table">
          <thead><tr><th>Counter</th><th class="text-right">Bills</th><th class="text-right">Sales</th><th class="text-right">Profit</th><th class="text-right">Share</th></tr></thead>
          <tbody>
            <tr v-for="r in counters" :key="r.counter">
              <td class="font-medium">{{ r.counter }}</td>
              <td class="tabular text-right">{{ r.invoices }}</td>
              <td class="tabular text-right">{{ money(r.amount) }}</td>
              <td class="tabular text-right" :class="r.profit < 0 ? 'text-rose-600' : 'text-emerald-700'">{{ money(r.profit) }}</td>
              <td class="tabular text-right text-slate-500">{{ counterTotal ? Math.round(r.amount / counterTotal * 100) : 0 }}%</td>
            </tr>
          </tbody>
        </table>
      </Panel>
      <Panel title="Payment modes" :loading="loading && !d" :empty="!!d && !d.by_mode.length" empty-text="No payments in this period">
        <BarList :rows="(d?.by_mode || []).map((r) => ({ label: r.mode_of_payment, value: r.amount }))" :format="money" color="bg-sky-500" />
      </Panel>
    </div>

    <div class="flex justify-end">
      <RouterLink to="/reports" class="btn-secondary">Detailed reports <ArrowRight class="h-4 w-4" /></RouterLink>
    </div>
  </div>
</template>
