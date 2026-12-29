<script setup>
// "Return" from the billing screen: find the invoice first.
import { ref, watch } from 'vue'
import { api } from '@/api'
import { useSession } from '@/stores/session'
import { money, fmtDate, debounce, daysAgo, today } from '@/utils/format'
import { toastError } from '@/stores/toast'
import Modal from './Modal.vue'
import { Search, Loader2 } from 'lucide-vue-next'

const emit = defineEmits(['close', 'pick'])
const s = useSession()
const q = ref('')
const rows = ref([])
const busy = ref(false)
const days = Number(s.settings.return_days || 0)
const search = debounce(async () => {
  busy.value = true
  try {
    rows.value = (await api.invoices({ profile: s.profileName, search: q.value, from_date: days ? daysAgo(days) : daysAgo(365), to_date: today(), page_length: 15 })).filter((i) => !i.is_return)
  } catch (e) { toastError(e) } finally { busy.value = false }
}, 300)
watch(q, search, { immediate: true })
</script>

<template>
  <Modal title="Return: find the invoice" size="md" @close="emit('close')">
    <div class="relative mb-3">
      <Search class="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" />
      <input v-model="q" class="input h-10 pl-9" placeholder="Invoice number, customer name or mobile" autofocus />
    </div>
    <div class="max-h-[55vh] overflow-y-auto">
      <div v-if="busy && !rows.length" class="flex justify-center p-6"><Loader2 class="h-5 w-5 animate-spin text-slate-400" /></div>
      <button v-for="i in rows" :key="i.name" class="flex w-full items-center justify-between border-b border-slate-100 px-2 py-2.5 text-left hover:bg-slate-50" @click="emit('pick', i.name)">
        <div><div class="font-medium text-brand-700">{{ i.name }}</div><div class="text-xs text-slate-500">{{ fmtDate(i.posting_date) }} {{ String(i.posting_time).slice(0, 5) }} · {{ i.customer_name }}</div></div>
        <div class="font-semibold">{{ money(i.rounded_total || i.grand_total) }}</div>
      </button>
      <p v-if="!busy && !rows.length" class="p-6 text-center text-sm text-slate-400">No invoices found</p>
    </div>
  </Modal>
</template>
