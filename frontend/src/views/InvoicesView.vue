<script setup>
import { ref, onMounted, watch, nextTick } from 'vue'
import { api } from '@/api'
import { useSession } from '@/stores/session'
import { money, fmtDate, today, daysAgo, debounce } from '@/utils/format'
import { toastError } from '@/stores/toast'
import Modal from '@/components/Modal.vue'
import ReceiptView from '@/components/ReceiptView.vue'
import { printReceipt as printFromFrame } from '@/utils/print'
import ReturnModal from '@/components/ReturnModal.vue'
import { Search, Printer, Undo2, Loader2 } from 'lucide-vue-next'

const s = useSession()
const rows = ref([])
const loading = ref(false)
const q = ref('')
const from = ref(daysAgo(6))
const to = ref(today())
const page = ref(0)
const PAGE = 50
const more = ref(false)

const current = ref(null)
const showReturn = ref(false)

async function load(reset = true) {
  if (reset) page.value = 0
  loading.value = true
  try {
    const r = await api.invoices({ profile: s.profileName, search: q.value, from_date: from.value, to_date: to.value, start: page.value * PAGE, page_length: PAGE })
    rows.value = reset ? r : rows.value.concat(r)
    more.value = r.length === PAGE
  } catch (e) { toastError(e) } finally { loading.value = false }
}
watch(q, debounce(() => load(), 300))
watch([from, to], () => load())
onMounted(load)

async function open(name) {
  try { current.value = await api.invoice(name) } catch (e) { toastError(e) }
}
function print() { nextTick(printFromFrame) }
function onReturned(r) {
  showReturn.value = false
  current.value = r
  load()
}
function statusClass(r) {
  if (r.is_return) return 'bg-violet-100 text-violet-700'
  if (r.status === 'Credit Note Issued') return 'bg-slate-100 text-slate-600'
  if (r.outstanding_amount > 0) return 'bg-amber-100 text-amber-700'
  return 'bg-emerald-100 text-emerald-700'
}
</script>

<template>
  <div class="page-wrap">
    <div class="mb-4 flex flex-wrap items-end gap-3">
      <div class="relative min-w-60 flex-1">
        <Search class="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
        <input v-model="q" class="input pl-9" placeholder="Invoice no. or customer" />
      </div>
      <div><label class="label">From</label><input v-model="from" type="date" class="input" /></div>
      <div><label class="label">To</label><input v-model="to" type="date" class="input" /></div>
    </div>
    <div class="card overflow-x-auto">
      <table class="table">
        <thead><tr><th>Invoice</th><th>Date</th><th>Customer</th><th class="text-right">Total</th><th class="text-right">Due</th><th>Status</th></tr></thead>
        <tbody>
          <tr v-for="r in rows" :key="r.name" class="cursor-pointer" @click="open(r.name)">
            <td class="font-medium text-brand-700">{{ r.name }}</td>
            <td>{{ fmtDate(r.posting_date) }} <span class="text-slate-400">{{ String(r.posting_time).slice(0, 5) }}</span></td>
            <td>{{ r.customer_name }}</td>
            <td class="text-right font-medium">{{ money(r.rounded_total || r.grand_total) }}</td>
            <td class="text-right" :class="r.outstanding_amount > 0 ? 'text-amber-700' : 'text-slate-400'">{{ money(r.outstanding_amount) }}</td>
            <td><span class="badge" :class="statusClass(r)">{{ r.is_return ? 'Return' : r.status }}</span></td>
          </tr>
          <tr v-if="!rows.length && !loading"><td colspan="6" class="py-10 text-center text-slate-400">No invoices in this period</td></tr>
        </tbody>
      </table>
      <div v-if="loading" class="flex justify-center p-4"><Loader2 class="h-5 w-5 animate-spin text-slate-400" /></div>
      <div v-else-if="more" class="p-3 text-center"><button class="btn-secondary" @click="page++; load(false)">Load more</button></div>
    </div>

    <Modal v-if="current" :title="current.name" size="sm" @close="current = null">
      <div class="max-h-[60vh] overflow-y-auto rounded-lg bg-slate-100 p-2"><ReceiptView :inv="current" /></div>
      <div v-if="current.returns?.length" class="mt-3 rounded-lg bg-violet-50 p-3 text-xs text-violet-800">
        <div class="mb-1 font-semibold">Returns against this invoice</div>
        <button v-for="r in current.returns" :key="r.name" class="flex w-full justify-between hover:underline" @click="open(r.name)">
          <span>{{ r.name }} · {{ fmtDate(r.posting_date) }}</span><span>{{ money(r.grand_total) }}</span>
        </button>
      </div>
      <template #footer>
        <button v-if="!current.is_return" class="btn-secondary text-rose-600" @click="showReturn = true"><Undo2 class="h-4 w-4" /> Return items</button>
        <button class="btn-primary" @click="print"><Printer class="h-4 w-4" /> Print</button>
      </template>
    </Modal>

    <ReturnModal v-if="showReturn" :invoice="current.name" @close="showReturn = false" @done="onReturned" />
  </div>
</template>
