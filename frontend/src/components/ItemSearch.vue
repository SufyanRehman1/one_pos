<script setup>
// Item search box used by purchase / stock forms. Enter on an exact barcode picks it directly.
import { ref, watch } from 'vue'
import { api } from '@/api'
import { useSession } from '@/stores/session'
import { debounce, money, qty } from '@/utils/format'
import { toastError } from '@/stores/toast'
import { Search } from 'lucide-vue-next'

const props = defineProps({ placeholder: { type: String, default: 'Search item or scan barcode…' } })
const emit = defineEmits(['pick'])
const s = useSession()
const q = ref('')
const open = ref(false)
const rows = ref([])
const active = ref(0)
const input = ref(null)

const run = debounce(async () => {
  if (!q.value.trim()) { rows.value = []; return }
  try {
    rows.value = await api.listItems({ profile: s.profileName, search: q.value, page_length: 15 })
    active.value = 0
  } catch (e) { toastError(e) }
}, 200)
watch(q, () => { open.value = true; run() })

async function enter() {
  const code = q.value.trim()
  if (!code) return
  if (rows.value.length) return pick(rows.value[active.value] || rows.value[0])
  try {
    const r = await api.listItems({ profile: s.profileName, search: code, page_length: 1 })
    if (r.length) pick(r[0])
  } catch (e) { toastError(e) }
}
function pick(r) {
  emit('pick', r)
  q.value = ''
  rows.value = []
  open.value = false
  input.value?.focus()
}
function onBlur() { setTimeout(() => (open.value = false), 150) }
function move(d) { active.value = Math.max(0, Math.min(rows.value.length - 1, active.value + d)) }
defineExpose({ focus: () => input.value?.focus() })
</script>

<template>
  <div class="relative">
    <Search class="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
    <input ref="input" v-model="q" class="input pl-9" :placeholder="placeholder"
      @keydown.enter.prevent="enter" @keydown.down.prevent="move(1)" @keydown.up.prevent="move(-1)"
      @blur="onBlur" @focus="open = true" />
    <div v-if="open && rows.length" class="absolute z-30 mt-1 max-h-80 w-full overflow-y-auto rounded-lg bg-white shadow-lg ring-1 ring-slate-200">
      <button v-for="(r, i) in rows" :key="r.item_code" class="flex w-full items-center justify-between gap-3 px-3 py-2 text-left text-sm"
        :class="i === active ? 'bg-brand-50' : 'hover:bg-slate-50'" @mousedown.prevent="pick(r)">
        <div class="min-w-0">
          <div class="truncate font-medium">{{ r.item_name }}</div>
          <div class="text-xs text-slate-500">{{ r.item_code }} · {{ r.item_group }}</div>
        </div>
        <div class="shrink-0 text-right text-xs">
          <div class="font-medium text-slate-700">{{ money(r.selling_rate) }}</div>
          <div class="text-slate-500">Stock: {{ qty(r.stock_qty) }}</div>
        </div>
      </button>
    </div>
  </div>
</template>
