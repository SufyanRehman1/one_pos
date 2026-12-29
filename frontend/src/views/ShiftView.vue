<script setup>
import { printReceipt } from '@/utils/print'
// Shift: open / close with ERPNext POS Opening & Closing Entry, Z-report, history.
import { ref, computed, onMounted, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '@/api'
import { useSession } from '@/stores/session'
import { money, fmtDate } from '@/utils/format'
import { toast, toastError } from '@/stores/toast'
import Modal from '@/components/Modal.vue'
import ZReport from '@/components/ZReport.vue'
import ExpenseModal from '@/components/ExpenseModal.vue'
import { confirmDialog } from '@/stores/dialog'
import { Printer, Loader2, Lock, PlayCircle, ShoppingCart, EyeOff, Plus, Banknote, Trash2, Paperclip } from 'lucide-vue-next'

const s = useSession()
const router = useRouter()
const preview = ref(null)
const counted = ref({})
const remarks = ref('')
const busy = ref(false)
const loading = ref(false)
const z = ref(null)
const history = ref([])
const t = (d) => String(d || '').slice(11, 16)
const showExpense = ref(false)
const expenses = ref([])
async function loadExpenses() {
  expenses.value = s.shift?.open ? await api.expenses({ profile: s.profileName, opening_entry: s.shift.name }) : []
}
async function onExpense() { showExpense.value = false; await load() }
async function cancelExpense(e) {
  const ok = await confirmDialog({ title: 'Cancel this expense?', message: `${e.category} · ${money(e.amount)}\nIts Journal Entry will be cancelled too.`, confirmText: 'Cancel expense', danger: true })
  if (!ok) return
  try { await api.cancelExpense(e.name); toast('Expense cancelled'); await load() } catch (err) { toastError(err) }
}
const activeExpenses = computed(() => expenses.value.filter((e) => e.docstatus === 1))
const remarksNeeded = computed(() => {
  const lim = preview.value?.remarks_limit
  if (!lim || !preview.value.show_expected) return false
  return preview.value.payments.some((p) => counted.value[p.mode_of_payment] !== '' && Math.abs(counted.value[p.mode_of_payment] - p.expected_amount) > lim)
})

async function load() {
  loading.value = true
  try {
    await s.refreshShift()
    preview.value = null
    if (s.shift?.open && s.shift.can_close) {
      preview.value = await api.closingPreview(s.profileName)
      counted.value = Object.fromEntries(preview.value.payments.map((p) => [p.mode_of_payment, '']))
    }
    await loadExpenses()
    history.value = await api.closings(s.profileName)
  } catch (e) { toastError(e) } finally { loading.value = false }
}
onMounted(load)

const allCounted = computed(() => preview.value && Object.values(counted.value).every((v) => v !== '' && v !== null))

async function close() {
  busy.value = true
  try {
    const rows = Object.entries(counted.value).map(([mode_of_payment, closing_amount]) => ({ mode_of_payment, closing_amount: Number(closing_amount || 0) }))
    z.value = await api.closeShift({ profile: s.profileName, opening_entry: preview.value.opening_entry, counted: rows, remarks: remarks.value })
    toast(`Shift closed (${z.value.name})`)
    remarks.value = ''
    await load()
  } catch (e) { toastError(e) } finally { busy.value = false }
}
async function openZ(name) {
  try { z.value = await api.closingSummary(name) } catch (e) { toastError(e) }
}
function printZ() { nextTick(printReceipt) }
function diffClass(v) { return Math.abs(v) < 1 ? 'text-emerald-600' : v < 0 ? 'text-rose-600' : 'text-amber-600' }
</script>

<template>
  <div class="mx-auto max-w-4xl space-y-4 p-4 sm:p-5 lg:p-6">
    <div v-if="loading && !s.shift" class="flex justify-center p-10"><Loader2 class="h-6 w-6 animate-spin text-slate-400" /></div>

    <!-- no shift -->
    <div v-else-if="s.shift && !s.shift.open" class="card flex flex-wrap items-center justify-between gap-3 p-5">
      <div>
        <h2 class="font-semibold">No shift open on {{ s.profile.name }}</h2>
        <p class="text-sm text-slate-500">Open a shift from the billing screen to start selling.</p>
      </div>
      <button class="btn-primary" @click="router.push('/pos')"><PlayCircle class="h-4 w-4" /> Open shift</button>
    </div>

    <!-- someone else's shift, and I can't close it -->
    <div v-else-if="s.shift?.open && !s.shift.can_close" class="card flex items-center gap-3 p-5">
      <Lock class="h-5 w-5 text-amber-600" />
      <p class="text-sm text-slate-600">{{ s.profile.name }} is open by <b>{{ s.shift.user_name }}</b>. Only they or a manager can close it.</p>
    </div>

    <!-- closing form -->
    <div v-else-if="preview" class="card p-5">
      <div class="mb-4 flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 class="text-lg font-semibold">Close shift · {{ preview.user_name }}</h2>
          <p class="text-sm text-slate-500">{{ s.profile.name }} · opened {{ fmtDate(preview.period_start_date) }} {{ t(preview.period_start_date) }} · {{ preview.opening_entry }}</p>
        </div>
        <button v-if="s.shift.is_mine && !s.shift.outdated" class="btn-secondary" @click="router.push('/pos')"><ShoppingCart class="h-4 w-4" /> Back to billing</button>
      </div>
      <div class="mb-5 grid grid-cols-2 gap-3" :class="preview.show_expected ? 'sm:grid-cols-4' : ''">
        <div class="rounded-lg bg-slate-50 p-3"><div class="text-xs text-slate-500">Sales invoices</div><div class="text-xl font-bold">{{ preview.invoices }}</div></div>
        <div class="rounded-lg bg-slate-50 p-3"><div class="text-xs text-slate-500">Returns</div><div class="text-xl font-bold text-violet-700">{{ preview.returns_count }}</div></div>
        <template v-if="preview.show_expected">
          <div class="rounded-lg bg-slate-50 p-3"><div class="text-xs text-slate-500">Net total</div><div class="text-xl font-bold">{{ money(preview.net_total) }}</div></div>
          <div class="rounded-lg bg-slate-50 p-3"><div class="text-xs text-slate-500">Grand total</div><div class="text-xl font-bold">{{ money(preview.grand_total) }}</div></div>
        </template>
      </div>

      <div class="mb-5 rounded-xl ring-1 ring-slate-200">
        <div class="flex items-center justify-between px-4 py-3">
          <h3 class="flex items-center gap-2 font-semibold"><Banknote class="h-4 w-4 text-slate-500" /> Expenses paid from the drawer</h3>
          <button v-if="s.shift.is_mine || s.isManager" class="btn-secondary py-1.5" @click="showExpense = true"><Plus class="h-4 w-4" /> Add expense</button>
        </div>
        <table v-if="expenses.length" class="table">
          <tbody>
            <tr v-for="e in expenses" :key="e.name" :class="e.docstatus === 2 ? 'opacity-40 line-through' : ''">
              <td class="w-16 text-slate-400">{{ t(e.creation) }}</td>
              <td><span class="font-medium">{{ e.category }}</span><span v-if="e.remarks" class="text-slate-500"> · {{ e.remarks }}</span>
                <a v-if="e.attachment" :href="e.attachment" target="_blank" class="ml-1 inline-flex text-brand-700"><Paperclip class="h-3.5 w-3.5" /></a></td>
              <td class="text-slate-500">{{ e.mode_of_payment }}</td>
              <td class="text-right font-semibold">{{ money(e.amount) }}</td>
              <td class="w-10 text-right"><button v-if="s.isManager && e.docstatus === 1" class="btn-ghost p-1 text-rose-600" title="Cancel" @click="cancelExpense(e)"><Trash2 class="h-4 w-4" /></button></td>
            </tr>
            <tr class="font-semibold"><td colspan="3" class="text-right">Total</td><td class="text-right">{{ money(activeExpenses.reduce((a, e) => a + e.amount, 0)) }}</td><td /></tr>
          </tbody>
        </table>
        <p v-else class="px-4 pb-3 text-sm text-slate-400">No expenses in this shift.</p>
      </div>

      <h3 class="mb-2 font-semibold">Count the drawer</h3>
      <p v-if="!preview.show_expected" class="mb-3 flex items-center gap-1.5 text-xs text-slate-500"><EyeOff class="h-3.5 w-3.5" /> Blind count: enter what you counted. Expected amounts and the difference are shown after closing.</p>
      <table class="table mb-4">
        <thead><tr><th>Mode</th><th class="text-right">Opening</th><th v-if="preview.show_expected" class="text-right">Expected</th><th class="w-44 text-right">Counted</th><th v-if="preview.show_expected" class="text-right">Difference</th></tr></thead>
        <tbody>
          <tr v-for="p in preview.payments" :key="p.mode_of_payment">
            <td class="font-medium">{{ p.mode_of_payment }}</td>
            <td class="text-right text-slate-500">{{ money(p.opening_amount) }}</td>
            <td v-if="preview.show_expected" class="text-right">{{ money(p.expected_amount) }}</td>
            <td><input v-model="counted[p.mode_of_payment]" type="number" step="any" min="0" class="input py-1 text-right" placeholder="0" /></td>
            <td v-if="preview.show_expected" class="text-right font-semibold" :class="counted[p.mode_of_payment] === '' ? 'text-slate-300' : diffClass(counted[p.mode_of_payment] - p.expected_amount)">
              {{ counted[p.mode_of_payment] === '' ? '—' : money(counted[p.mode_of_payment] - p.expected_amount) }}
            </td>
          </tr>
        </tbody>
      </table>
      <div class="flex flex-wrap items-end gap-3">
        <div class="flex-1">
          <label class="label">Remarks{{ remarksNeeded ? ' *' : '' }}</label>
          <input v-model="remarks" class="input" :class="remarksNeeded && !remarks ? 'border-amber-400' : ''" :placeholder="remarksNeeded ? 'Explain the difference' : 'Optional'" />
        </div>
        <button class="btn-primary h-11" :disabled="busy || !allCounted" @click="close"><Loader2 v-if="busy" class="h-4 w-4 animate-spin" /> Close shift (POS Closing Entry)</button>
      </div>
    </div>

    <!-- history -->
    <div class="card overflow-x-auto">
      <h3 class="px-4 pt-4 font-semibold">Closed shifts</h3>
      <table class="table mt-2">
        <thead><tr><th>Closing</th><th>Cashier</th><th>Opened</th><th>Closed</th><th class="text-right">Grand total</th><th class="text-right">Difference</th><th></th></tr></thead>
        <tbody>
          <tr v-for="h in history" :key="h.name">
            <td class="font-mono text-xs">{{ h.name }}</td>
            <td>{{ h.user_name }}</td>
            <td>{{ fmtDate(h.period_start_date) }} {{ t(h.period_start_date) }}</td>
            <td>{{ fmtDate(h.period_end_date) }} {{ t(h.period_end_date) }}</td>
            <td class="text-right">{{ money(h.grand_total) }}</td>
            <td class="text-right font-semibold" :class="diffClass(h.difference)">{{ money(h.difference) }}</td>
            <td class="text-right"><button class="btn-ghost p-1.5" title="Z-report" @click="openZ(h.name)"><Printer class="h-4 w-4" /></button></td>
          </tr>
          <tr v-if="!history.length"><td colspan="7" class="py-8 text-center text-slate-400">No closed shifts yet</td></tr>
        </tbody>
      </table>
    </div>

 <ExpenseModal v-if="showExpense" @close="showExpense = false" @saved="onExpense" />

    <Modal v-if="z" :title="`Z-report · ${z.name}`" size="sm" @close="z = null">
      <div class="max-h-[65vh] overflow-y-auto rounded-lg bg-slate-100 p-2"><ZReport :z="z" /></div>
      <template #footer>
        <button class="btn-secondary" @click="z = null">Close</button>
        <button class="btn-primary" @click="printZ"><Printer class="h-4 w-4" /> Print</button>
      </template>
    </Modal>
  </div>
</template>
