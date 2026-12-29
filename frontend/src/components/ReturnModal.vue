<script setup>
// Item-wise (partial) return of a POS invoice.
import { ref, computed, onMounted } from 'vue'
import { api } from '@/api'
import { useSession } from '@/stores/session'
import { money, qty } from '@/utils/format'
import { toast, toastError } from '@/stores/toast'
import Modal from './Modal.vue'
import { Loader2, Undo2 } from 'lucide-vue-next'

const s = useSession()
const props = defineProps({ invoice: { type: String, required: true } })
const emit = defineEmits(['close', 'done'])

const r = ref(null)
const lines = ref([])
const mode = ref('')
const refund = ref(null) // null = automatic
const reason = ref('')
const busy = ref(false)

onMounted(async () => {
  try {
    r.value = await api.returnable(props.invoice)
    lines.value = r.value.items.map((d) => ({ ...d, ret: 0 }))
    mode.value = r.value.payments[0]?.mode_of_payment || r.value.modes[0] || ''
  } catch (e) { toastError(e); emit('close') }
})

const estimate = computed(() => lines.value.reduce((a, d) => a + Number(d.ret || 0) * d.rate, 0))
const autoRefund = computed(() => Math.max(estimate.value - (r.value?.outstanding_amount || 0), 0))
const anything = computed(() => lines.value.some((d) => Number(d.ret) > 0))
const nothingLeft = computed(() => lines.value.length && lines.value.every((d) => d.returnable_qty <= 0))
function all() { lines.value.forEach((d) => (d.ret = d.returnable_qty)) }
function none() { lines.value.forEach((d) => (d.ret = 0)) }

async function submit() {
  busy.value = true
  try {
    const items = lines.value.filter((d) => Number(d.ret) > 0).map((d) => ({ name: d.name, qty: Number(d.ret) }))
    const res = await api.returnInvoice({
      name: props.invoice, items, refund_mode: mode.value, reason: reason.value, profile: s.profileName,
      refund_amount: refund.value === null || refund.value === '' ? undefined : Number(refund.value),
    })
    const refunded = Math.abs(res.payments.reduce((a, p) => a + p.amount, 0))
    toast(`Return ${res.name} saved${refunded ? ` · refund ${money(refunded)}` : ''}`)
    emit('done', res)
  } catch (e) { toastError(e) } finally { busy.value = false }
}
</script>

<template>
  <Modal :title="`Return items · ${invoice}`" size="lg" @close="emit('close')">
    <div v-if="!r" class="flex justify-center p-10"><Loader2 class="h-6 w-6 animate-spin text-slate-400" /></div>
    <template v-else>
      <div class="mb-3 flex items-center justify-between text-sm">
        <span class="text-slate-600">{{ r.customer_name }}<span v-if="r.outstanding_amount > 0" class="ml-2 badge bg-amber-100 text-amber-700">Owes {{ money(r.outstanding_amount) }}</span></span>
        <span class="flex gap-2"><button class="btn-ghost py-1" @click="all">Return all</button><button class="btn-ghost py-1" @click="none">Clear</button></span>
      </div>
      <p v-if="nothingLeft" class="rounded-lg bg-slate-50 p-4 text-sm text-slate-500">Everything on this invoice has already been returned.</p>
      <table v-else class="table mb-4">
        <thead><tr><th>Item</th><th class="text-right">Sold</th><th class="text-right">Returned</th><th class="text-right">Rate</th><th class="w-32 text-right">Return qty</th></tr></thead>
        <tbody>
          <tr v-for="d in lines" :key="d.name" :class="d.returnable_qty <= 0 ? 'opacity-40' : ''">
            <td><div class="font-medium">{{ d.item_name }}</div><div class="text-xs text-slate-500">{{ d.uom }}</div></td>
            <td class="text-right">{{ qty(d.qty) }}</td>
            <td class="text-right">{{ d.returned_qty ? qty(d.returned_qty) : '—' }}</td>
            <td class="text-right">{{ money(d.rate) }}</td>
            <td><input v-model.number="d.ret" type="number" min="0" :max="d.returnable_qty" step="any" class="input py-1 text-right" :disabled="d.returnable_qty <= 0" @focus="$event.target.select()" /></td>
          </tr>
        </tbody>
      </table>
      <div v-if="!nothingLeft" class="grid gap-3 sm:grid-cols-3">
        <div><label class="label">Refund via</label><select v-model="mode" class="input"><option v-for="m in r.modes" :key="m">{{ m }}</option></select></div>
        <div>
          <label class="label">Refund amount</label>
          <input v-model="refund" type="number" min="0" step="any" class="input text-right" :placeholder="`Auto: ${money(autoRefund, false)}`" />
        </div>
        <div><label class="label">Reason</label><input v-model="reason" class="input" placeholder="Optional" /></div>
        <p class="text-xs text-slate-500 sm:col-span-3">
          Return value ≈ <b>{{ money(estimate) }}</b> (taxes and bill discount are applied by ERPNext).
          <template v-if="r.outstanding_amount > 0">It first reduces the customer's balance of {{ money(r.outstanding_amount) }}; only the rest is refunded.</template>
        </p>
      </div>
    </template>
    <template #footer>
      <button class="btn-secondary" @click="emit('close')">Cancel</button>
      <button class="btn-danger" :disabled="busy || !anything" @click="submit"><Loader2 v-if="busy" class="h-4 w-4 animate-spin" /><Undo2 v-else class="h-4 w-4" /> Confirm return</button>
    </template>
  </Modal>
</template>
