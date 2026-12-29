<script setup>
import { computed, onActivated, onMounted, ref } from 'vue'
import { api } from '@/api'
import { useSession } from '@/stores/session'
import { money, qty } from '@/utils/format'
import { toastError } from '@/stores/toast'
import KpiCard from './KpiCard.vue'
import Panel from './Panel.vue'
import MiniBars from './MiniBars.vue'
import {
  ShoppingCart, ReceiptText, Wallet, Undo2, Package, Boxes, Truck, Tags, Barcode, Clock, ArrowRight, RefreshCw,
  Banknote, Smartphone, CreditCard, CircleDollarSign, Sunrise, Sun, Moon, AlertTriangle,
} from 'lucide-vue-next'

const s = useSession()
const d = ref(null)
const loading = ref(true)
const error = ref('')

async function load() {
  loading.value = true
  error.value = ''
  try { d.value = await api.cashierHome(s.profileName) } catch (e) { error.value = e.message } finally { loading.value = false }
}
onMounted(load)
onActivated(load)

const hour = new Date().getHours()
const greeting = hour < 12 ? 'Good morning' : hour < 17 ? 'Good afternoon' : 'Good evening'
const greetIcon = hour < 12 ? Sunrise : hour < 17 ? Sun : Moon
const todayLabel = new Date().toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long' })
const shift = computed(() => d.value?.shift || {})
const shiftOpen = computed(() => shift.value.open && shift.value.is_mine)
const openedAt = computed(() => shift.value.period_start_date ? new Date(shift.value.period_start_date.replace(' ', 'T')).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' }) : '')
const openingCash = computed(() => (shift.value.balance_details || []).reduce((t, r) => t + Number(r.opening_amount || 0), 0))
const collected = computed(() => (d.value?.payments || []).reduce((t, r) => t + r.amount, 0))
const modeIcon = (r) => (r.type === 'Cash' ? Banknote : /jazz|easy|wallet|mobile/i.test(r.mode) ? Smartphone : r.type === 'Bank' ? CreditCard : CircleDollarSign)
const hourly = computed(() => (d.value?.hourly || []).map((h) => ({ label: `${h.hour % 12 || 12}${h.hour < 12 ? 'a' : 'p'}`, value: h.amount })))

const actions = computed(() => [
  { to: '/pos', label: 'Billing', icon: ShoppingCart, show: true },
  { to: '/invoices', label: 'My bills', icon: ReceiptText, show: true },
  { to: '/shift', label: 'Shift', icon: Wallet, show: true },
  { to: '/items', label: 'Items', icon: Package, show: s.features.includes('items') },
  { to: '/stock', label: 'Stock', icon: Boxes, show: s.features.includes('stock') },
  { to: '/purchase', label: 'Purchase', icon: Truck, show: s.features.includes('purchase') },
  { to: '/pricing', label: 'Pricing', icon: Tags, show: s.features.includes('pricing') },
  { to: '/labels', label: 'Labels', icon: Barcode, show: s.features.includes('labels') },
].filter((a) => a.show))
</script>

<template>
  <div class="page">
    <!-- greeting + shift -->
    <div class="grid gap-4 lg:grid-cols-[minmax(0,1fr)_22rem]">
      <div class="hero">
        <div class="flex items-center gap-2 text-sm text-white/80"><component :is="greetIcon" class="h-4 w-4" />{{ greeting }}</div>
        <h1 class="mt-1 text-2xl font-bold text-white sm:text-3xl">{{ s.fullName }}</h1>
        <p class="mt-1 text-sm text-white/70">{{ todayLabel }} · {{ s.profileName }}</p>
        <div class="mt-5 flex flex-wrap gap-2">
          <RouterLink to="/pos" class="hero-btn"><ShoppingCart class="h-4 w-4" />{{ shiftOpen ? 'Start billing' : 'Open shift & bill' }}<ArrowRight class="h-4 w-4" /></RouterLink>
          <button class="hero-btn-ghost" :disabled="loading" @click="load"><RefreshCw class="h-4 w-4" :class="loading && 'animate-spin'" />Refresh</button>
        </div>
      </div>
      <div class="card flex flex-col p-5">
        <div class="flex items-center justify-between">
          <span class="text-[15px] font-semibold text-slate-900">My shift</span>
          <span class="badge" :class="shiftOpen ? 'bg-emerald-50 text-emerald-700' : 'bg-slate-100 text-slate-600'">
            <span class="mr-1.5 h-1.5 w-1.5 rounded-full" :class="shiftOpen ? 'bg-emerald-500' : 'bg-slate-400'" />{{ shiftOpen ? 'Open' : 'Closed' }}
          </span>
        </div>
        <template v-if="shiftOpen">
          <dl class="mt-4 space-y-2 text-sm">
            <div class="flex justify-between"><dt class="text-slate-500">Opened at</dt><dd class="font-medium">{{ openedAt }}</dd></div>
            <div class="flex justify-between"><dt class="text-slate-500">Opening cash</dt><dd class="tabular font-medium">{{ money(openingCash) }}</dd></div>
            <div class="flex justify-between"><dt class="text-slate-500">Collected so far</dt><dd class="tabular font-semibold text-slate-900">{{ money(collected) }}</dd></div>
          </dl>
          <p v-if="shift.outdated" class="mt-3 flex items-start gap-1.5 rounded-lg bg-amber-50 p-2 text-xs text-amber-800"><AlertTriangle class="mt-px h-3.5 w-3.5 shrink-0" />This shift is from an earlier day. Close it before billing.</p>
          <RouterLink to="/shift" class="btn-secondary mt-4 w-full"><Clock class="h-4 w-4" />Close shift</RouterLink>
        </template>
        <template v-else>
          <p class="mt-3 text-sm text-slate-500">{{ shift.open ? `This counter is in use by ${shift.user_name}.` : 'Open your shift with the cash in the drawer to start billing.' }}</p>
          <RouterLink to="/pos" class="btn-primary mt-4 w-full"><Wallet class="h-4 w-4" />Open shift</RouterLink>
        </template>
      </div>
    </div>

    <div v-if="error" class="card flex items-center gap-3 p-4 text-sm text-rose-700"><AlertTriangle class="h-5 w-5" />{{ error }}<button class="btn-secondary ml-auto" @click="load">Try again</button></div>

    <!-- today -->
    <div class="grid grid-cols-2 gap-3 lg:grid-cols-4">
      <KpiCard label="My sales today" :value="money(d?.sales)" :sub="d ? `${d.bills} bill${d.bills === 1 ? '' : 's'} · ${qty(d.items)} items` : ''" :icon="CircleDollarSign" tone="brand" />
      <KpiCard label="Bills" :value="d?.bills ?? '–'" :sub="d?.bills ? `Avg ${money(d.avg_bill)}` : 'No bills yet'" :icon="ReceiptText" tone="sky" />
      <KpiCard label="Returns" :value="money(d?.returns_amount)" :sub="d ? `${d.returns} return${d.returns === 1 ? '' : 's'}` : ''" :icon="Undo2" tone="rose" />
      <KpiCard label="On credit (udhaar)" :value="money(d?.credit)" sub="Still to collect" :icon="Wallet" tone="amber" />
    </div>

    <div class="grid gap-4 lg:grid-cols-3">
      <Panel title="Money by payment mode" sub="Today, after change given back" :loading="loading && !d" :empty="!!d && !d.payments.length" empty-text="No payments yet today">
        <ul class="divide-y divide-slate-100">
          <li v-for="r in d?.payments" :key="r.mode" class="flex items-center gap-3 py-2.5">
            <span class="flex h-9 w-9 items-center justify-center rounded-xl bg-slate-100 text-slate-600"><component :is="modeIcon(r)" class="h-4 w-4" /></span>
            <span class="flex-1 text-sm font-medium text-slate-700">{{ r.mode }}</span>
            <span class="tabular text-sm font-semibold text-slate-900">{{ money(r.amount) }}</span>
          </li>
        </ul>
        <div class="mt-2 flex justify-between border-t border-slate-200 pt-3 text-sm font-semibold"><span>Total collected</span><span class="tabular">{{ money(collected) }}</span></div>
      </Panel>
      <Panel title="Sales by hour" :loading="loading && !d" :empty="!!d && !d.bills" empty-text="Your first bill will show here" class="lg:col-span-2">
        <MiniBars :rows="hourly" :format="money" />
      </Panel>
    </div>

    <div class="grid gap-4 lg:grid-cols-3">
      <Panel title="My recent bills" class="lg:col-span-2" flush :loading="loading && !d" :empty="!!d && !d.recent.length" empty-text="No bills yet today">
        <template #actions><RouterLink to="/invoices" class="btn-ghost px-2 py-1 text-xs">All bills <ArrowRight class="h-3.5 w-3.5" /></RouterLink></template>
        <table class="table">
          <thead><tr><th>Bill</th><th>Time</th><th>Customer</th><th class="text-right">Amount</th></tr></thead>
          <tbody>
            <tr v-for="r in d?.recent" :key="r.name">
              <td class="font-medium">{{ r.name }} <span v-if="r.is_return" class="badge ml-1 bg-rose-50 text-rose-700">Return</span><span v-else-if="r.outstanding_amount > 0" class="badge ml-1 bg-amber-50 text-amber-700">Credit</span></td>
              <td class="text-slate-500">{{ r.posting_time }}</td>
              <td class="max-w-40 truncate">{{ r.customer_name }}</td>
              <td class="tabular text-right font-medium">{{ money(r.total) }}</td>
            </tr>
          </tbody>
        </table>
      </Panel>
      <Panel title="Quick actions">
        <div class="grid grid-cols-3 gap-2">
          <RouterLink v-for="a in actions" :key="a.to" :to="a.to" class="quick">
            <component :is="a.icon" class="h-5 w-5 text-brand-600" />{{ a.label }}
          </RouterLink>
        </div>
      </Panel>
    </div>
  </div>
</template>
