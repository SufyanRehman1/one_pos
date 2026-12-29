<script setup>
// Step 1 of an exchange: find the earlier invoice and choose what comes back.
import { ref, computed, watch } from 'vue'
import { api } from '@/api'
import { useSession } from '@/stores/session'
import { money, qty, fmtDate, debounce, daysAgo, today } from '@/utils/format'
import { toastError } from '@/stores/toast'
import Modal from './Modal.vue'
import { Search, Loader2, ArrowRight, ArrowLeftRight } from 'lucide-vue-next'

const emit = defineEmits(['close', 'start'])
const s = useSession()
const q = ref('')
const found = ref([])
const searching = ref(false)
const r = ref(null) // returnable
const lines = ref([])
const preview = ref(null)
const previewing = ref(false)
const days = Number(s.settings.return_days || 0)

const search = debounce(async () => {
  searching.value = true
  try {
    found.value = (await api.invoices({ profile: s.profileName, search: q.value, from_date: days ? daysAgo(days) : daysAgo(365), to_date: today(), page_length: 15 }))
      .filter((i) => !i.is_return)
  } catch (e) { toastError(e) } finally { searching.value = false }
}, 300)
watch(q, search, { immediate: true })

async function pick(name) {
  try {
    r.value = await api.returnable(name)
    lines.value = r.value.items.map((d) => ({ ...d, ret: 0 }))
    preview.value = null
  } catch (e) { toastError(e) }
}
const chosen = computed(() => lines.value.filter((d) => Number(d.ret) > 0).map((d) => ({ name: d.name, qty: Number(d.ret) })))
const refresh = debounce(async () => {
  if (!chosen.value.length) { preview.value = null; return }
  previewing.value = true
  try { preview.value = await api.previewReturn({ name: r.value.name, items: chosen.value, profile: s.profileName }) } catch (e) { toastError(e); preview.value = null } finally { previewing.value = false }
}, 350)
watch(chosen, refresh, { deep: true })

function start() {
  emit('start', {
    invoice: r.value.name,
    customer: { name: r.value.customer, label: r.value.customer_name },
    return_items: chosen.value,
    lines: lines.value.filter((d) => Number(d.ret) > 0).map((d) => ({ item_name: d.item_name, qty: Number(d.ret), uom: d.uom, rate: d.rate })),
    value: preview.value.total,
    credit: preview.value.refund,
    owed: preview.value.owed,
  })
}
</script>

<template>
  <Modal :title="r ? `Exchange · ${r.name}` : 'Exchange: find the invoice'" size="lg" @close="emit('close')">
    <template v-if="!r">
      <div class="relative mb-3">
        <Search class="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" />
        <input v-model="q" class="input h-10 pl-9" placeholder="Invoice number, customer name or mobile" autofocus />
      </div>
      <p v-if="days" class="mb-2 text-xs text-slate-500">Showing sales from the last {{ days }} days (exchange limit).</p>
      <div class="max-h-[50vh] overflow-y-auto">
        <div v-if="searching && !found.length" class="flex justify-center p-6"><Loader2 class="h-5 w-5 animate-spin text-slate-400" /></div>
        <button v-for="i in found" :key="i.name" class="flex w-full items-center justify-between border-b border-slate-100 px-2 py-2.5 text-left hover:bg-slate-50" @click="pick(i.name)">
          <div><div class="font-medium text-brand-700">{{ i.name }}</div><div class="text-xs text-slate-500">{{ fmtDate(i.posting_date) }} {{ String(i.posting_time).slice(0, 5) }} · {{ i.customer_name }}</div></div>
          <div class="text-right"><div class="font-semibold">{{ money(i.rounded_total || i.grand_total) }}</div><div class="text-xs text-slate-500">{{ i.status }}</div></div>
        </button>
        <p v-if="!searching && !found.length" class="p-6 text-center text-sm text-slate-400">No invoices found</p>
      </div>
    </template>

    <template v-else>
      <div class="mb-3 flex items-center justify-between text-sm">
        <span class="text-slate-600">{{ r.customer_name }} · {{ fmtDate(r.posting_date) }}</span>
        <button class="btn-ghost py-1" @click="r = null">Choose another invoice</button>
      </div>
      <table class="table mb-3">
        <thead><tr><th>Item</th><th class="text-right">Sold</th><th class="text-right">Returned</th><th class="text-right">Rate</th><th class="w-32 text-right">Bring back</th></tr></thead>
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
      <div class="flex items-center justify-between rounded-xl bg-violet-50 px-4 py-3 text-violet-900">
        <span class="flex items-center gap-2 text-sm"><ArrowLeftRight class="h-4 w-4" /> Value of items coming back</span>
        <span class="flex items-center gap-2 text-lg font-bold"><Loader2 v-if="previewing" class="h-4 w-4 animate-spin" />{{ preview ? money(preview.total) : '—' }}</span>
      </div>
      <p v-if="preview && preview.owed > 0" class="mt-2 text-xs text-amber-700">The customer still owes {{ money(preview.owed) }} on this invoice, so only {{ money(preview.refund) }} counts as credit for the new items.</p>
    </template>
    <template #footer>
      <button class="btn-secondary" @click="emit('close')">Cancel</button>
      <button v-if="r" class="btn-primary" :disabled="!preview || previewing" @click="start">Choose new items <ArrowRight class="h-4 w-4" /></button>
    </template>
  </Modal>
</template>
