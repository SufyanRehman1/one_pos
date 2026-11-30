<script setup>
// Search-as-you-type picker for Customer / Supplier, with "create new".
import { ref, watch, computed } from 'vue'
import { api } from '@/api'
import { debounce } from '@/utils/format'
import { toast, toastError } from '@/stores/toast'
import { UserPlus, X, Search } from 'lucide-vue-next'
import Modal from './Modal.vue'

const props = defineProps({
  modelValue: Object, // {name, label, mobile_no}
  type: { type: String, default: 'customer' }, // customer | supplier
  placeholder: String,
  defaultLabel: String,
})
const emit = defineEmits(['update:modelValue'])

const q = ref('')
const open = ref(false)
const results = ref([])
const showNew = ref(false)
const form = ref({ name: '', mobile_no: '' })
const saving = ref(false)

const isCustomer = computed(() => props.type === 'customer')

const search = debounce(async () => {
  try {
    const rows = isCustomer.value ? await api.customers(q.value) : await api.suppliers(q.value)
    results.value = rows.map((r) => ({
      name: r.name,
      label: r.customer_name || r.supplier_name || r.name,
      mobile_no: r.mobile_no,
    }))
  } catch (e) { toastError(e) }
}, 250)

watch(q, () => { if (open.value) search() })

function focus() { open.value = true; search() }
function pick(r) { emit('update:modelValue', r); open.value = false; q.value = '' }
function clear() { emit('update:modelValue', null) }
function blur() { setTimeout(() => (open.value = false), 150) }

function startNew() {
  form.value = { name: q.value, mobile_no: '' }
  showNew.value = true
  open.value = false
}

defineExpose({ startNew })

async function save() {
  saving.value = true
  try {
    const r = isCustomer.value
      ? await api.createCustomer({ customer_name: form.value.name, mobile_no: form.value.mobile_no })
      : await api.createSupplier({ supplier_name: form.value.name, mobile_no: form.value.mobile_no })
    pick({ name: r.name, label: r.customer_name || r.supplier_name, mobile_no: r.mobile_no })
    toast(`${isCustomer.value ? 'Customer' : 'Supplier'} created`)
    showNew.value = false
  } catch (e) { toastError(e) } finally { saving.value = false }
}
</script>

<template>
  <div class="relative">
    <div v-if="modelValue" class="flex items-center justify-between rounded-lg border border-brand-500 bg-brand-50 px-3 py-2 text-sm">
      <div class="min-w-0">
        <div class="truncate font-medium text-slate-900">{{ modelValue.label }}</div>
        <div v-if="modelValue.mobile_no" class="text-xs text-slate-500">{{ modelValue.mobile_no }}</div>
      </div>
      <button class="btn-ghost p-1" title="Clear" @click="clear"><X class="h-4 w-4" /></button>
    </div>
    <div v-else class="relative">
      <Search class="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
      <input v-model="q" class="input pl-9 pr-10" :placeholder="placeholder || (defaultLabel ? `Walk-in: ${defaultLabel}` : 'Search…')"
        @focus="focus" @blur="blur" />
      <button class="absolute right-1.5 top-1.5 rounded-md p-1 text-brand-700 hover:bg-brand-50" title="New" @mousedown.prevent="startNew">
        <UserPlus class="h-4 w-4" />
      </button>
    </div>
    <div v-if="open && !modelValue" class="absolute z-30 mt-1 max-h-72 w-full overflow-y-auto rounded-lg bg-white shadow-lg ring-1 ring-slate-200">
      <button v-for="r in results" :key="r.name" class="block w-full px-3 py-2 text-left text-sm hover:bg-slate-50" @mousedown.prevent="pick(r)">
        <div class="font-medium">{{ r.label }}</div>
        <div class="text-xs text-slate-500">{{ r.name }}<span v-if="r.mobile_no"> · {{ r.mobile_no }}</span></div>
      </button>
      <button class="flex w-full items-center gap-2 border-t border-slate-100 px-3 py-2 text-left text-sm font-medium text-brand-700 hover:bg-brand-50" @mousedown.prevent="startNew">
        <UserPlus class="h-4 w-4" /> New {{ type }}<span v-if="q">: "{{ q }}"</span>
      </button>
    </div>

    <Modal v-if="showNew" :title="`New ${type}`" size="sm" @close="showNew = false">
      <form class="space-y-3" @submit.prevent="save">
        <div><label class="label">Name</label><input v-model="form.name" class="input" required autofocus /></div>
        <div><label class="label">Mobile</label><input v-model="form.mobile_no" class="input" placeholder="03xx-xxxxxxx" /></div>
        <button class="btn-primary w-full" :disabled="saving">Save</button>
      </form>
    </Modal>
  </div>
</template>
