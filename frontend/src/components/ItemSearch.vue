<script setup>
// Item search box used by purchase / stock / label forms. Shows a list as soon as it is clicked,
// filters while typing. Enter on an exact barcode picks it directly.
import { ref, watch } from 'vue'
import { api } from '@/api'
import { useSession } from '@/stores/session'
import { debounce, money, qty } from '@/utils/format'
import { toastError } from '@/stores/toast'
import { Search, Loader2, Package } from 'lucide-vue-next'

const props = defineProps({ placeholder: { type: String, default: 'Search item or scan barcode…' } })
const emit = defineEmits(['pick'])
const s = useSession()
const q = ref('')
const open = ref(false)
const rows = ref([])
const active = ref(0)
const input = ref(null)

const loading = ref(false)
const rowsFor = ref(null) // the search text the current list belongs to
let seq = 0
async function fetchRows() {
  const my = ++seq
  loading.value = true
  try {
    const term = q.value.trim()
    const r = await api.listItems({ profile: s.profileName, search: term, page_length: term ? 20 : 40 })
    if (my === seq) { rows.value = r; rowsFor.value = term; active.value = 0 }
  } catch (e) { toastError(e) } finally { if (my === seq) loading.value = false }
}
const run = debounce(fetchRows, 200)
watch(q, () => { open.value = true; run() })
function onFocus() {
  open.value = true
  if (!rows.value.length || !q.value.trim()) fetchRows()
}
function close() { open.value = false }

async function enter() {
  const code = q.value.trim()
  // pick from the list only if it is the list for what is typed now (a fast barcode scan may beat the search)
  if (open.value && rows.value.length && rowsFor.value === code) return pick(rows.value[active.value] || rows.value[0])
  if (!code) return
  try {
    const r = await api.listItems({ profile: s.profileName, search: code, page_length: 1 })
    if (r.length) pick(r[0])
  } catch (e) { toastError(e) }
}
function pick(r) {
  emit('pick', r)
  q.value = ''
  open.value = false
  input.value?.focus()
}
function onBlur() { setTimeout(() => (open.value = false), 150) }
function move(d) {
  open.value = true
  active.value = Math.max(0, Math.min(rows.value.length - 1, active.value + d))
  document.getElementById(`is-row-${active.value}`)?.scrollIntoView({ block: 'nearest' })
}
defineExpose({ focus: () => input.value?.focus() })
</script>

<template>
  <div class="relative">
    <Search class="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
    <input ref="input" v-model="q" class="input pl-9" :placeholder="placeholder" autocomplete="off"
      @keydown.enter.prevent="enter" @keydown.down.prevent="move(1)" @keydown.up.prevent="move(-1)" @keydown.esc="close"
      @blur="onBlur" @focus="onFocus" @click="open = true" />
    <div v-if="open" class="absolute z-30 mt-1 w-full overflow-hidden rounded-lg bg-white shadow-lg ring-1 ring-slate-200">
      <div class="flex items-center justify-between border-b border-slate-100 px-3 py-1.5 text-[11px] text-slate-400">
        <span>{{ q.trim() ? `Results for “${q.trim()}”` : 'All items · type to filter' }}</span>
        <span class="flex items-center gap-1"><Loader2 v-if="loading" class="h-3 w-3 animate-spin" /> ↑ ↓ Enter</span>
      </div>
      <div class="max-h-80 overflow-y-auto">
        <button v-for="(r, i) in rows" :id="`is-row-${i}`" :key="r.item_code" class="flex w-full items-center gap-3 px-3 py-2 text-left text-sm"
          :class="i === active ? 'bg-brand-50' : 'hover:bg-slate-50'" @mousedown.prevent="pick(r)" @mousemove="active = i">
          <span class="force-light flex h-9 w-9 shrink-0 items-center justify-center overflow-hidden rounded-md bg-white ring-1 ring-slate-200">
            <img v-if="r.image" :src="r.image" class="h-full w-full object-contain" alt="" loading="lazy" />
            <Package v-else class="h-4 w-4 text-slate-300" />
          </span>
          <div class="min-w-0 flex-1">
            <div class="truncate font-medium">{{ r.item_name }}</div>
            <div class="truncate text-xs text-slate-500">{{ r.item_code }} · {{ r.item_group }}</div>
          </div>
          <div class="shrink-0 text-right text-xs">
            <div class="font-medium text-slate-700">{{ r.selling_rate ? money(r.selling_rate) : '—' }}</div>
            <div class="text-slate-500">Stock: {{ qty(r.stock_qty) }}</div>
          </div>
        </button>
        <div v-if="!rows.length && !loading" class="px-3 py-5 text-center text-sm text-slate-400">
          {{ q.trim() ? 'No items match' : 'No items yet' }}
        </div>
        <div v-if="!rows.length && loading" class="flex justify-center py-5"><Loader2 class="h-4 w-4 animate-spin text-slate-400" /></div>
      </div>
    </div>
  </div>
</template>
