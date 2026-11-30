<script setup>
// Size / colour picker for an item template (ERPNext Item Variants).
import { ref, computed, onMounted } from 'vue'
import { api } from '@/api'
import { useSession } from '@/stores/session'
import { money, qty } from '@/utils/format'
import { toastError } from '@/stores/toast'
import Modal from './Modal.vue'
import { Loader2, Minus, Plus, Package } from 'lucide-vue-next'

const props = defineProps({ template: { type: String, required: true } })
const emit = defineEmits(['close', 'add'])
const s = useSession()
const d = ref(null)
const pick = ref({})
const count = ref(1)

onMounted(async () => {
  try {
    d.value = await api.variants(s.profileName, props.template)
    // preselect the first in-stock variant
    const first = d.value.variants.find((v) => v.actual_qty > 0 || !v.is_stock_item) || d.value.variants[0]
    if (first) pick.value = { ...first.attrs }
  } catch (e) { toastError(e); emit('close') }
})

function matches(v, sel) { return Object.entries(sel).every(([a, val]) => v.attrs[a] === val) }
const chosen = computed(() => d.value?.variants.find((v) => d.value.attributes.every((a) => v.attrs[a.attribute] === pick.value[a.attribute])))
// a value is available when some variant has it together with the other current choices
function state(attr, val) {
  const others = Object.fromEntries(Object.entries(pick.value).filter(([a]) => a !== attr))
  const list = d.value.variants.filter((v) => v.attrs[attr] === val && matches(v, others))
  if (!list.length) return 'none'
  return list.some((v) => v.actual_qty > 0 || !v.is_stock_item) ? 'ok' : 'out'
}
function choose(attr, val) {
  pick.value = { ...pick.value, [attr]: val }
  if (!chosen.value) {
    // keep the click, drop other choices that don't fit
    const v = d.value.variants.find((x) => x.attrs[attr] === val)
    if (v) pick.value = { ...v.attrs }
  }
}
function add() { emit('add', chosen.value, count.value) }
</script>

<template>
  <Modal :title="d ? d.item_name : 'Choose option'" size="md" @close="emit('close')">
    <div v-if="!d" class="flex justify-center p-10"><Loader2 class="h-6 w-6 animate-spin text-slate-400" /></div>
    <div v-else class="grid gap-5 sm:grid-cols-[11rem_1fr]">
      <div class="force-light flex aspect-square items-center justify-center overflow-hidden rounded-2xl bg-white ring-1 ring-slate-200">
        <img v-if="chosen?.image || d.image" :src="chosen?.image || d.image" class="h-full w-full object-contain p-2" alt="" />
        <Package v-else class="h-12 w-12 text-slate-300" />
      </div>
      <div class="space-y-4">
        <div v-for="a in d.attributes" :key="a.attribute">
          <div class="mb-1.5 text-xs font-semibold uppercase tracking-wide text-slate-500">{{ a.attribute }}<span v-if="pick[a.attribute]" class="ml-1 normal-case text-slate-700">· {{ pick[a.attribute] }}</span></div>
          <div class="flex flex-wrap gap-2">
            <button v-for="v in a.values" :key="v" type="button" :disabled="state(a.attribute, v) === 'none'"
              class="min-w-11 rounded-lg px-3 py-1.5 text-sm font-medium ring-1 transition disabled:cursor-not-allowed disabled:opacity-30"
              :class="pick[a.attribute] === v ? 'bg-brand-600 text-white ring-brand-600' : state(a.attribute, v) === 'out' ? 'bg-white text-slate-400 line-through ring-slate-200' : 'bg-white text-slate-700 ring-slate-300 hover:ring-brand-500'"
              @click="choose(a.attribute, v)">{{ v }}</button>
          </div>
        </div>
        <div v-if="chosen" class="flex items-end justify-between gap-3 rounded-xl bg-slate-50 p-3">
          <div class="min-w-0">
            <div class="text-xl font-bold text-slate-900">{{ money(chosen.rate) }}</div>
            <div class="text-xs" :class="chosen.stock_status === 'out' ? 'text-rose-600' : chosen.stock_status === 'low' ? 'text-amber-600' : 'text-emerald-600'">
              {{ chosen.is_stock_item ? `${qty(chosen.actual_qty)} in stock` : 'Service' }}</div>
            <div class="truncate font-mono text-[11px] text-slate-400">{{ chosen.item_code }}
            </div>
          </div>
          <div class="flex shrink-0 items-center rounded-lg bg-white ring-1 ring-slate-300">
            <button class="px-2.5 py-1.5" @click="count = Math.max(1, count - 1)"><Minus class="h-4 w-4" /></button>
            <span class="w-8 text-center font-semibold tabular">{{ count }}</span>
            <button class="px-2.5 py-1.5" @click="count++"><Plus class="h-4 w-4" /></button>
          </div>
        </div>
        <p v-else class="text-sm text-slate-500">This combination is not available.</p>
      </div>
    </div>
    <template #footer>
      <button class="btn-secondary" @click="emit('close')">Cancel</button>
      <button class="btn-primary min-w-32" :disabled="!chosen || !chosen.rate" @click="add"><Plus class="h-4 w-4" /> Add to cart</button>
    </template>
  </Modal>
</template>
