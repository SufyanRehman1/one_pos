<script setup>
// Record a petty-cash expense paid from the drawer (One POS Expense -> Journal Entry).
import { ref, computed } from 'vue'
import { api } from '@/api'
import { useSession } from '@/stores/session'
import { money } from '@/utils/format'
import { toast, toastError } from '@/stores/toast'
import Modal from './Modal.vue'
import { Loader2, Camera, X } from 'lucide-vue-next'

const emit = defineEmits(['close', 'saved'])
const s = useSession()
const cats = computed(() => s.settings.expense_categories || [])
const cashMode = (s.profile.payments.find((p) => p.type === 'Cash') || s.profile.payments[0])?.mode_of_payment
const form = ref({ category: cats.value[0]?.category || '', amount: '', mode_of_payment: cashMode, remarks: '' })
const file = ref(null)
const preview = ref(null)
const busy = ref(false)
const fileInput = ref(null)
const limit = computed(() => (s.isManager ? 0 : Number(s.settings.expense_max_cashier || 0)))
const QUICK = [100, 200, 500, 1000]

function onFile(e) {
  const f = e.target.files?.[0]
  e.target.value = ''
  if (!f) return
  if (!f.type.startsWith('image/')) return toast('Choose a photo', 'error')
  file.value = f
  preview.value = URL.createObjectURL(f)
}
async function save() {
  busy.value = true
  try {
    const r = await api.addExpense({ profile: s.profileName, ...form.value, amount: Number(form.value.amount || 0) }, file.value)
    toast(`Expense saved: ${r.category} ${money(r.amount)}`)
    emit('saved', r)
  } catch (e) { toastError(e) } finally { busy.value = false }
}
</script>

<template>
  <Modal title="Add expense (petty cash)" size="sm" @close="emit('close')">
    <div v-if="!cats.length" class="rounded-lg bg-amber-50 p-4 text-sm text-amber-800">
      No expense categories yet. A manager can add them in <b>Settings → Expenses</b>.
    </div>
    <form v-else class="space-y-3" @submit.prevent="save">
      <div>
        <label class="label">Category</label>
        <div class="flex flex-wrap gap-2">
          <button v-for="c in cats" :key="c.category" type="button" class="rounded-full px-3 py-1.5 text-sm ring-1"
            :class="form.category === c.category ? 'bg-slate-900 text-white ring-slate-900' : 'bg-white text-slate-700 ring-slate-300 hover:bg-slate-50'"
            @click="form.category = c.category">{{ c.category }}</button>
        </div>
      </div>
      <div>
        <label class="label">Amount</label>
        <input v-model="form.amount" type="number" min="0" step="any" class="input h-11 text-right text-lg font-semibold" autofocus required />
        <div class="mt-2 flex gap-2"><button v-for="q in QUICK" :key="q" type="button" class="btn-ghost py-1 text-xs ring-1 ring-slate-200" @click="form.amount = q">{{ q }}</button></div>
        <p v-if="limit" class="mt-1 text-xs text-slate-500">Up to {{ money(limit) }} per expense.</p>
      </div>
      <div><label class="label">Paid from</label><select v-model="form.mode_of_payment" class="input"><option v-for="p in s.profile.payments" :key="p.mode_of_payment">{{ p.mode_of_payment }}</option></select></div>
      <div><label class="label">Details{{ s.settings.expense_require_remarks ? ' *' : '' }}</label><input v-model="form.remarks" class="input" placeholder="What was it for?" :required="!!s.settings.expense_require_remarks" /></div>
      <div class="flex items-center gap-3">
        <button type="button" class="btn-secondary py-1.5" @click="fileInput.click()"><Camera class="h-4 w-4" /> Receipt photo</button>
        <div v-if="preview" class="relative h-12 w-12 overflow-hidden rounded ring-1 ring-slate-200">
          <img :src="preview" class="h-full w-full object-cover" alt="" />
          <button type="button" class="absolute right-0 top-0 rounded-bl bg-white/90 p-0.5" @click="file = null; preview = null"><X class="h-3 w-3" /></button>
        </div>
        <input ref="fileInput" type="file" accept="image/*" capture="environment" class="hidden" @change="onFile" />
      </div>
      <button class="btn-primary h-11 w-full" :disabled="busy || !form.amount || !form.category"><Loader2 v-if="busy" class="h-4 w-4 animate-spin" /> Save expense</button>
    </form>
  </Modal>
</template>
