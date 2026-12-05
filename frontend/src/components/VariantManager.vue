<script setup>
// Variants of a template item: list / reprice the existing ones and create new ones
// (pick values per attribute; every combination becomes a variant with price, barcode and opening stock).
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '@/api'
import { useSession } from '@/stores/session'
import { money, qty } from '@/utils/format'
import { toast, toastError } from '@/stores/toast'
import Modal from '@/components/Modal.vue'
import { Loader2, Plus, Pencil, Tag, Check, Package, Layers, Sparkles } from 'lucide-vue-next'

const props = defineProps({ template: { type: String, required: true } })
const emit = defineEmits(['close', 'edit', 'changed'])
const s = useSession()
const router = useRouter()

const info = ref(null)
const attrValues = ref({}) // { Size: ['S', 'M', ...] }
const loading = ref(true)
const sel = ref({}) // { Size: Set(['S']) }
const newValue = ref({})
const lines = ref({}) // key -> { rate, opening_qty, barcode }
const allRate = ref('')
const allQty = ref('')
const creating = ref(false)
const picked = ref(new Set())
const priceEdits = ref({})

async function load() {
  loading.value = true
  try {
    const [t, attrs] = await Promise.all([api.templateVariants(s.profileName, props.template), api.itemAttributes()])
    info.value = t
    const map = {}
    for (const a of attrs) map[a.name] = a.values.map((v) => v.value)
    attrValues.value = map
    for (const a of t.attributes) if (!sel.value[a]) sel.value[a] = new Set()
    if (allRate.value === '' && t.variant_rate) allRate.value = t.variant_rate
  } catch (e) { toastError(e) } finally { loading.value = false }
}
onMounted(load)

const keyOf = (attrs) => info.value.attributes.map((a) => attrs[a]).join('|')
const existing = computed(() => new Set((info.value?.variants || []).map((v) => keyOf(v.attrs))))

// every combination of the chosen values (in the template's attribute order)
const combos = computed(() => {
  if (!info.value) return []
  let out = [{}]
  for (const a of info.value.attributes) {
    const vals = (attrValues.value[a] || []).filter((v) => sel.value[a]?.has(v))
    if (!vals.length) return []
    out = out.flatMap((c) => vals.map((v) => ({ ...c, [a]: v })))
  }
  return out.map((attrs) => {
    const key = keyOf(attrs)
    if (!lines.value[key]) lines.value[key] = { rate: '', opening_qty: '', barcode: '' }
    return { key, attrs, label: info.value.attributes.map((a) => attrs[a]).join(' · '), exists: existing.value.has(key), line: lines.value[key] }
  })
})
const toCreate = computed(() => combos.value.filter((c) => !c.exists))

function toggleValue(a, v) {
  const n = new Set(sel.value[a]); n.has(v) ? n.delete(v) : n.add(v); sel.value = { ...sel.value, [a]: n }
}
function selectAll(a) {
  const all = attrValues.value[a] || []
  const n = sel.value[a]?.size === all.length ? new Set() : new Set(all)
  sel.value = { ...sel.value, [a]: n }
}
async function addValue(a) {
  const v = (newValue.value[a] || '').trim()
  if (!v) return
  try {
    const r = await api.addAttributeValue(a, v)
    if (!attrValues.value[a].includes(r.value)) attrValues.value[a].push(r.value)
    const n = new Set(sel.value[a]); n.add(r.value); sel.value = { ...sel.value, [a]: n }
    newValue.value[a] = ''
  } catch (e) { toastError(e) }
}

async function create() {
  if (!toCreate.value.length) return
  creating.value = true
  try {
    const rows = toCreate.value.map((c) => ({
      attrs: c.attrs,
      rate: c.line.rate !== '' ? c.line.rate : allRate.value,
      opening_qty: c.line.opening_qty !== '' ? c.line.opening_qty : allQty.value,
      barcode: c.line.barcode,
    }))
    const r = await api.createVariants(s.profileName, props.template, rows)
    toast(`${r.created.length} variant(s) created${r.skipped.length ? `, ${r.skipped.length} already existed` : ''}`)
    for (const a of info.value.attributes) sel.value[a] = new Set()
    lines.value = {}
    allQty.value = ''
    await load()
    emit('changed')
  } catch (e) { toastError(e) } finally { creating.value = false }
}

async function savePrice(v) {
  const rate = priceEdits.value[v.item_code]
  if (rate === undefined || rate === '' || Number(rate) === Number(v.selling_rate)) return
  try {
    await api.updatePrices(s.profileName, [{ item_code: v.item_code, selling_rate: rate }])
    v.selling_rate = Number(rate)
    toast(`${v.item_name}: ${money(rate)}`)
    emit('changed')
  } catch (e) { toastError(e) }
}
function togglePick(code) { const n = new Set(picked.value); n.has(code) ? n.delete(code) : n.add(code); picked.value = n }
function printLabels(all = false) {
  const codes = all ? info.value.variants.map((v) => v.item_code) : [...picked.value]
  if (codes.length) router.push({ path: '/labels', query: { items: codes.join(',') } })
}
</script>

<template>
  <Modal :title="info ? `Variants · ${info.item_name}` : 'Variants'" size="xl" @close="emit('close')">
    <div v-if="loading && !info" class="flex h-40 items-center justify-center text-slate-400"><Loader2 class="h-5 w-5 animate-spin" /></div>
    <div v-else-if="info" class="space-y-6">
      <!-- existing -->
      <section>
        <div class="mb-2 flex items-center justify-between gap-2">
          <h3 class="flex items-center gap-2 font-semibold"><Layers class="h-4 w-4 text-brand-600" /> {{ info.variants.length }} variant(s)
            <span class="text-xs font-normal text-slate-500">· {{ info.attributes.join(', ') }}</span></h3>
          <div class="flex gap-2">
            <button class="btn-secondary text-sm" :disabled="!picked.size" @click="printLabels(false)"><Tag class="h-4 w-4" /> Labels<span v-if="picked.size"> ({{ picked.size }})</span></button>
            <button class="btn-secondary text-sm" :disabled="!info.variants.length" @click="printLabels(true)">All labels</button>
          </div>
        </div>
        <div class="max-h-72 overflow-auto rounded-xl ring-1 ring-slate-200">
          <table class="table">
            <thead><tr><th class="w-8"></th><th v-for="a in info.attributes" :key="a">{{ a }}</th><th>Code / barcode</th><th class="w-36 text-right">Price</th><th class="text-right">Stock</th><th></th></tr></thead>
            <tbody>
              <tr v-if="!info.variants.length"><td :colspan="info.attributes.length + 5" class="py-6 text-center text-slate-400">No variants yet · create them below</td></tr>
              <tr v-for="v in info.variants" :key="v.item_code" :class="v.disabled ? 'opacity-50' : ''">
                <td><input type="checkbox" :checked="picked.has(v.item_code)" @change="togglePick(v.item_code)" /></td>
                <td v-for="a in info.attributes" :key="a" class="font-medium">{{ v.attrs[a] || '—' }}</td>
                <td class="text-xs"><div>{{ v.item_code }}</div><div class="font-mono text-slate-500">{{ v.barcode || '—' }}</div></td>
                <td class="text-right">
                  <input :value="priceEdits[v.item_code] ?? v.selling_rate" type="number" min="0" step="any" class="input py-1 text-right"
                    @input="priceEdits[v.item_code] = $event.target.value" @change="savePrice(v)" @keydown.enter="$event.target.blur()" />
                </td>
                <td class="text-right" :class="v.stock_qty <= 0 ? 'text-rose-600' : ''">{{ qty(v.stock_qty) }}</td>
                <td class="text-right"><button class="btn-ghost p-1.5" title="Edit this variant" @click="emit('edit', v.item_code)"><Pencil class="h-4 w-4" /></button></td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <!-- create -->
      <section class="rounded-xl border border-dashed border-brand-300 bg-brand-50/40 p-4">
        <h3 class="mb-1 flex items-center gap-2 font-semibold"><Sparkles class="h-4 w-4 text-brand-600" /> Create variants</h3>
        <p class="mb-3 text-xs text-slate-500">Tick the values you need. Every combination becomes one variant (one value per attribute = one variant). A missing value? Type it and press Enter.</p>
        <div class="space-y-3">
          <div v-for="a in info.attributes" :key="a">
            <div class="mb-1 flex items-center gap-2">
              <span class="text-sm font-semibold">{{ a }}</span>
              <button class="text-xs text-brand-700 hover:underline" @click="selectAll(a)">{{ sel[a]?.size === (attrValues[a] || []).length ? 'Clear' : 'All' }}</button>
            </div>
            <div class="flex flex-wrap items-center gap-1.5">
              <button v-for="v in attrValues[a] || []" :key="v" class="chip" :class="sel[a]?.has(v) ? 'chip-active' : ''" @click="toggleValue(a, v)">
                <Check v-if="sel[a]?.has(v)" class="h-3.5 w-3.5" />{{ v }}
              </button>
              <div class="flex items-center gap-1">
                <input v-model="newValue[a]" class="input h-8 w-28 py-1 text-sm" :placeholder="`New ${a.toLowerCase()}`" @keydown.enter.prevent="addValue(a)" />
                <button class="btn-ghost p-1.5" :title="`Add a ${a} value`" @click="addValue(a)"><Plus class="h-4 w-4" /></button>
              </div>
            </div>
          </div>
        </div>

        <div v-if="combos.length" class="mt-4">
          <div class="mb-2 flex flex-wrap items-end gap-3">
            <div><label class="label">Price for all</label><input v-model="allRate" type="number" min="0" step="any" class="input w-32" /></div>
            <div><label class="label">Opening stock for all</label><input v-model="allQty" type="number" min="0" step="any" class="input w-32" placeholder="0" /></div>
            <p class="pb-2 text-xs text-slate-500">Barcodes are made automatically; type one only to use the maker's barcode.</p>
          </div>
          <div class="max-h-64 overflow-auto rounded-xl bg-white ring-1 ring-slate-200">
            <table class="table">
              <thead><tr><th>Variant</th><th class="w-32 text-right">Price</th><th class="w-28 text-right">Opening qty</th><th class="w-44">Barcode</th></tr></thead>
              <tbody>
                <tr v-for="c in combos" :key="c.key" :class="c.exists ? 'opacity-50' : ''">
                  <td class="font-medium">{{ c.label }} <span v-if="c.exists" class="badge ml-1 bg-slate-100 text-slate-500">already exists</span></td>
                  <td class="text-right"><input v-model="c.line.rate" :disabled="c.exists" type="number" min="0" step="any" class="input py-1 text-right" :placeholder="String(allRate || '')" /></td>
                  <td class="text-right"><input v-model="c.line.opening_qty" :disabled="c.exists" type="number" min="0" step="any" class="input py-1 text-right" :placeholder="String(allQty || 0)" /></td>
                  <td><input v-model="c.line.barcode" :disabled="c.exists" class="input py-1 font-mono text-xs" placeholder="auto" /></td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
        <div v-else class="mt-3 flex items-center gap-2 text-xs text-slate-400"><Package class="h-4 w-4" /> Choose at least one value for {{ info.attributes.join(' and ') }}.</div>
      </section>
    </div>
    <template #footer>
      <button class="btn-secondary" @click="emit('close')">Close</button>
      <button class="btn-primary" :disabled="!toCreate.length || creating" @click="create">
        <Loader2 v-if="creating" class="h-4 w-4 animate-spin" /><Plus v-else class="h-4 w-4" /> Create {{ toCreate.length || '' }} variant(s)
      </button>
    </template>
  </Modal>
</template>
