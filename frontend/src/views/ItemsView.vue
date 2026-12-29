<script setup>
import Cost from '@/components/Cost.vue'
import CostEye from '@/components/CostEye.vue'
import { ui } from '@/stores/ui'
import { ref, computed, onMounted, watch } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '@/api'
import { useSession } from '@/stores/session'
import { money, qty, debounce, downloadCSV } from '@/utils/format'
import { toast, toastError } from '@/stores/toast'
import Modal from '@/components/Modal.vue'
import ImagePicker from '@/components/ImagePicker.vue'
import VariantManager from '@/components/VariantManager.vue'
import { promptDialog } from '@/stores/dialog'
import { Plus, Search, Loader2, Pencil, Download, FolderPlus, Tag, Upload, Package, Wand2, Printer, Layers, X, CornerDownRight } from 'lucide-vue-next'

const s = useSession()
const canLabels = computed(() => s.canOpen({ roles: ['manager'], feature: 'labels' }))
const router = useRouter()
const selected = ref(new Set())
const pickable = computed(() => rows.value.filter((r) => !r.has_variants)) // a template has no barcode of its own
const allSelected = computed(() => pickable.value.length && pickable.value.every((r) => selected.value.has(r.item_code)))
function toggle(code) { const n = new Set(selected.value); n.has(code) ? n.delete(code) : n.add(code); selected.value = n }
function toggleAll() { selected.value = allSelected.value ? new Set() : new Set(pickable.value.map((r) => r.item_code)) }
function printLabels() { router.push({ path: '/labels', query: { items: [...selected.value].join(',') } }) }
const rows = ref([])
const loading = ref(false)
const q = ref('')
const group = ref('')
const showDisabled = ref(false)
const showVariants = ref(false)
const variantsOf = ref(null) // template open in the variant manager
const attributes = ref([]) // all Item Attributes with values
const masters = ref({ item_groups: [], uoms: [] })
const page = ref(0)
const PAGE = 50
const more = ref(false)

const editing = ref(null) // form object
const saving = ref(false)

async function load(reset = true) {
  if (reset) page.value = 0
  loading.value = true
  try {
    const r = await api.listItems({ profile: s.profileName, search: q.value, item_group: group.value, show_disabled: showDisabled.value ? 1 : 0, include_templates: 1, show_variants: showVariants.value ? 1 : 0, start: page.value * PAGE, page_length: PAGE })
    rows.value = reset ? r : rows.value.concat(r)
    more.value = r.length === PAGE
  } catch (e) { toastError(e) } finally { loading.value = false }
}
watch(q, debounce(() => load(), 300))
watch([group, showDisabled, showVariants], () => load())
onMounted(async () => {
  load()
  try { masters.value = await api.masters() } catch (e) { toastError(e) }
})

function blank() {
  return { is_existing: 0, item_code: '', item_name: '', item_group: masters.value.item_groups[0] || '', stock_uom: masters.value.uoms.includes('Nos') ? 'Nos' : masters.value.uoms[0], barcode: '', buying_rate: '', selling_rate: '', opening_qty: '', is_stock_item: 1, disabled: 0, description: '', has_variants: 0, attributes: [], variant_rate: '' }
}
function addNew() { editing.value = blank() }
function pickImage(p) { editing.value.imageFile = p.file; editing.value.imagePreview = p.preview; editing.value.imageRemoved = false }
function dropImage() { editing.value.imageFile = null; editing.value.imagePreview = null; editing.value.imageRemoved = true }
async function edit(r) {
  try {
    const d = await api.getItem(s.profileName, r.item_code)
    editing.value = { ...d, is_existing: 1 }
  } catch (e) { toastError(e) }
}
async function save(addAnother = false, printLabel = false) {
  saving.value = true
  try {
    const { imageFile, imageRemoved, imagePreview, ...data } = editing.value
    // a label needs a barcode: create one for existing items too when printing
    if (printLabel) data.auto_barcode = 1
    const r = await api.saveItem(s.profileName, data)
    if (imageFile) await api.uploadImage(r.item_code, imageFile)
    else if (imageRemoved && data.image) await api.removeImage(r.item_code)
    if (imagePreview) URL.revokeObjectURL(imagePreview)
    toast(r.barcode_created ? `Item ${r.item_name} saved · barcode ${r.barcode_created} created` : `Item ${r.item_name} saved (${r.item_code})`)
    if (r.has_variants && !data.is_existing) {
      // new template: go straight to creating its variants
      editing.value = null
      variantsOf.value = r.item_code
      load()
      return
    }
    if (printLabel) {
      editing.value = null
      router.push({ path: '/labels', query: { items: r.item_code } })
      return
    }
    editing.value = addAnother ? { ...blank(), item_group: editing.value.item_group, stock_uom: editing.value.stock_uom } : null
    load()
  } catch (e) { toastError(e) } finally { saving.value = false }
}
// ---------------------------------------------------------------- variants in the item form
async function loadAttributes() {
  if (!attributes.value.length) attributes.value = await api.itemAttributes().catch(() => [])
}
watch(() => editing.value?.has_variants, (v) => { if (v) loadAttributes() })
const freeAttributes = computed(() => attributes.value.filter((a) => !(editing.value?.attributes || []).includes(a.name)))
function addAttribute(e) {
  const v = e.target.value
  e.target.value = ''
  if (v === '__new') return newAttribute()
  if (v && !editing.value.attributes.includes(v)) editing.value.attributes.push(v)
}
async function newAttribute() {
  const name = await promptDialog({ title: 'New attribute', message: 'For example Size, Colour, Fit, Material', placeholder: 'Attribute name', confirmText: 'Next' })
  if (!name) return
  const vals = await promptDialog({ title: `Values for ${name}`, message: 'Separate with commas', placeholder: 'e.g. S, M, L, XL', confirmText: 'Create' })
  if (!vals) return
  try {
    let attr = name.trim()
    for (const v of vals.split(',').map((x) => x.trim()).filter(Boolean)) attr = (await api.addAttributeValue(attr, v)).attribute
    attributes.value = await api.itemAttributes()
    if (!editing.value.attributes.includes(attr)) editing.value.attributes.push(attr)
  } catch (e) { toastError(e) }
}
function removeAttribute(a) { editing.value.attributes = editing.value.attributes.filter((x) => x !== a) }
function openVariants(code) { editing.value = null; variantsOf.value = code }
async function editVariant(code) { variantsOf.value = null; await edit({ item_code: code }) }
function attrValues(name) { return (attributes.value.find((a) => a.name === name)?.values || []).map((v) => v.value).join(', ') }

const makingBarcode = ref(false)
async function makeBarcode() {
  makingBarcode.value = true
  try { editing.value.barcode = await api.newBarcode() } catch (e) { toastError(e) } finally { makingBarcode.value = false }
}
async function newGroup() {
  const name = await promptDialog({ title: 'New item group', placeholder: 'e.g. Beverages', confirmText: 'Create' })
  if (!name) return
  try {
    const g = await api.createItemGroup(name)
    if (!masters.value.item_groups.includes(g)) masters.value.item_groups.push(g)
    editing.value.item_group = g
  } catch (e) { toastError(e) }
}
function margin(f) {
  const sr = Number(f.selling_rate), br = Number(f.buying_rate)
  return sr && br ? (((sr - br) / sr) * 100).toFixed(1) : null
}
function exportCSV() {
  downloadCSV('items.csv', rows.value, [
    { key: 'item_code', label: 'Item Code' }, { key: 'item_name', label: 'Item Name' }, { key: 'item_group', label: 'Group' },
    { key: 'barcode', label: 'Barcode' }, ...(s.seeCost ? [{ key: 'buying_rate', label: 'Buying' }] : []), { key: 'selling_rate', label: 'Selling' },
    { key: 'stock_qty', label: 'Stock' }, { key: 'stock_uom', label: 'UOM' },
  ])
}
</script>

<template>
  <div class="page-wrap">
    <div class="mb-4 flex flex-wrap items-center gap-3">
      <div class="relative min-w-60 flex-1">
        <Search class="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
        <input v-model="q" class="input pl-9" placeholder="Search name, code or barcode" />
      </div>
      <select v-model="group" class="input w-48"><option value="">All groups</option><option v-for="g in masters.item_groups" :key="g">{{ g }}</option></select>
      <label class="flex items-center gap-2 text-sm text-slate-600" title="Also list each size / colour as its own line"><input v-model="showVariants" type="checkbox" /> Show variants</label>
      <label class="flex items-center gap-2 text-sm text-slate-600"><input v-model="showDisabled" type="checkbox" /> Show disabled</label>
      <button class="btn-secondary" @click="exportCSV"><Download class="h-4 w-4" /> CSV</button>
      <button v-if="s.isManager" class="btn-secondary" @click="router.push('/import')"><Upload class="h-4 w-4" /> Import</button>
      <button v-if="canLabels" class="btn-secondary" :disabled="!selected.size" @click="printLabels"><Tag class="h-4 w-4" /> Labels<span v-if="selected.size"> ({{ selected.size }})</span></button>
      <button class="btn-primary" @click="addNew"><Plus class="h-4 w-4" /> New item</button>
    </div>

    <div class="card overflow-x-auto">
      <table class="table">
        <thead><tr><th class="w-8"><input type="checkbox" :checked="allSelected" @change="toggleAll" /></th><th>Item</th><th>Group</th><th>Barcode</th><th v-if="s.seeCost" class="text-right whitespace-nowrap">Buying <CostEye /></th><th class="text-right">Selling</th><th v-if="s.seeCost" class="text-right whitespace-nowrap">Margin</th><th class="text-right">Stock</th><th></th></tr></thead>
        <tbody>
          <tr v-for="r in rows" :key="r.item_code" :class="r.disabled ? 'opacity-50' : ''">
            <td><input v-if="!r.has_variants" type="checkbox" :checked="selected.has(r.item_code)" @change="toggle(r.item_code)" /></td>
            <td>
              <div class="flex items-center gap-3">
                <div class="force-light flex h-10 w-10 shrink-0 items-center justify-center overflow-hidden rounded-lg bg-white ring-1 ring-slate-200">
                  <img v-if="r.image" :src="r.image" class="h-full w-full object-contain" alt="" loading="lazy" />
                  <Package v-else class="h-4 w-4 text-slate-300" />
                </div>
                <div>
                  <div class="flex items-center gap-1.5 font-medium">
                    <CornerDownRight v-if="r.variant_of" class="h-3.5 w-3.5 text-slate-400" />{{ r.item_name }}
                    <span v-if="r.has_variants" class="badge bg-violet-50 text-violet-700">{{ r.variant_count }} variant{{ r.variant_count === 1 ? '' : 's' }}</span>
                  </div>
                  <div class="text-xs text-slate-500">{{ r.item_code }}<span v-if="r.variant_label"> · {{ r.variant_label }}</span></div>
                </div>
              </div>
            </td>
            <td>{{ r.item_group }}</td>
            <td class="font-mono text-xs">{{ r.has_variants ? 'per variant' : r.barcode || '—' }}</td>
            <td v-if="s.seeCost" class="text-right"><Cost :value="r.has_variants ? null : r.buying_rate" /></td>
            <td class="text-right font-medium whitespace-nowrap">
              <template v-if="r.has_variants">{{ r.selling_rate ? money(r.selling_rate) : '—' }}<span v-if="r.rate_max > r.selling_rate"> – {{ money(r.rate_max) }}</span></template>
              <template v-else>{{ r.selling_rate ? money(r.selling_rate) : '—' }}</template>
            </td>
            <td v-if="s.seeCost" class="text-right" :class="r.margin_percent == null ? 'text-slate-300' : r.margin_percent < 0 ? 'text-rose-600' : 'text-emerald-700'"><Cost :value="r.margin_percent" percent /></td>
            <td class="text-right" :class="r.is_stock_item && r.stock_qty <= 0 ? 'text-rose-600 font-medium' : ''">{{ r.is_stock_item ? qty(r.stock_qty) + ' ' + r.stock_uom : 'service' }}</td>
            <td class="whitespace-nowrap text-right">
              <button v-if="r.has_variants" class="btn-ghost p-1.5 text-violet-700" title="Variants" @click="openVariants(r.item_code)"><Layers class="h-4 w-4" /></button>
              <button class="btn-ghost p-1.5" title="Edit" @click="edit(r)"><Pencil class="h-4 w-4" /></button>
            </td>
          </tr>
          <tr v-if="!rows.length && !loading"><td colspan="9" class="py-10 text-center text-slate-400">No items. Click "New item" to add one.</td></tr>
        </tbody>
      </table>
      <div v-if="loading" class="flex justify-center p-4"><Loader2 class="h-5 w-5 animate-spin text-slate-400" /></div>
      <div v-else-if="more" class="p-3 text-center"><button class="btn-secondary" @click="page++; load(false)">Load more</button></div>
    </div>

    <Modal v-if="editing" :title="editing.is_existing ? `Edit ${editing.item_code}` : 'New item'" size="lg" @close="editing = null">
      <form class="grid gap-4 sm:grid-cols-2" @submit.prevent="save(false)">
        <div class="sm:col-span-2"><ImagePicker :src="editing.imagePreview || (editing.imageRemoved ? null : editing.image)" @pick="pickImage" @remove="dropImage" /></div>
        <div class="sm:col-span-2"><label class="label">Item name *</label><input v-model="editing.item_name" class="input" required autofocus /></div>
        <div v-if="editing.variant_of" class="sm:col-span-2 rounded-lg bg-violet-50 px-3 py-2 text-sm text-violet-800">
          Variant <b>{{ editing.variant_label }}</b> of <b>{{ editing.variant_of }}</b>. Name, price, barcode and picture can be changed here.
        </div>
        <div v-if="!editing.variant_of" class="sm:col-span-2 rounded-xl border p-3" :class="editing.has_variants ? 'border-violet-300 bg-violet-50/50' : 'border-slate-200'">
          <label class="flex items-start gap-2.5" :class="editing.is_existing ? '' : 'cursor-pointer'">
            <input v-model="editing.has_variants" type="checkbox" class="mt-0.5" :true-value="1" :false-value="0" :disabled="!!editing.is_existing" />
            <span><b class="text-sm">This item has variants</b>
              <small class="block text-xs text-slate-500">Sizes, colours… Each variant has its own price, barcode and stock. {{ editing.is_existing && !editing.has_variants ? 'Make a new item to use variants.' : '' }}</small></span>
          </label>
          <div v-if="editing.has_variants" class="mt-3 space-y-2">
            <label class="label">Attributes</label>
            <div class="flex flex-wrap items-center gap-1.5">
              <span v-for="a in editing.attributes" :key="a" class="chip chip-active" :title="attrValues(a)">
                {{ a }}
                <button v-if="!editing.variant_count" type="button" class="opacity-70 hover:opacity-100" @click="removeAttribute(a)"><X class="h-3.5 w-3.5" /></button>
              </span>
              <select v-if="!editing.variant_count" class="input h-8 w-48 py-1 text-sm" @change="addAttribute">
                <option value="">+ Add attribute…</option>
                <option v-for="a in freeAttributes" :key="a.name" :value="a.name">{{ a.name }} ({{ a.values.length }})</option>
                <option value="__new">+ New attribute…</option>
              </select>
            </div>
            <p v-if="editing.variant_count" class="text-xs text-slate-500">{{ editing.variant_count }} variants exist, so attributes can't change. Add new values in Variants.</p>
            <button v-if="editing.is_existing" type="button" class="btn-secondary text-sm" @click="openVariants(editing.item_code)"><Layers class="h-4 w-4" /> Manage variants ({{ editing.variant_count }})</button>
          </div>
        </div>
        <div><label class="label">Item code</label><input v-model="editing.item_code" class="input" :disabled="!!editing.is_existing" placeholder="Auto if empty" /></div>
        <div v-if="!editing.has_variants">
          <label class="label">Barcode</label>
          <div class="flex gap-2">
            <input v-model="editing.barcode" class="input font-mono" :placeholder="editing.is_existing ? 'Scan here' : 'Scan, or leave empty: made automatically'" />
            <button type="button" class="btn-secondary px-2.5" title="Make a new barcode" :disabled="makingBarcode" @click="makeBarcode">
              <Loader2 v-if="makingBarcode" class="h-4 w-4 animate-spin" /><Wand2 v-else class="h-4 w-4" />
            </button>
          </div>
        </div>
        <div>
          <label class="label">Item group</label>
          <div class="flex gap-2">
            <select v-model="editing.item_group" class="input"><option v-for="g in masters.item_groups" :key="g">{{ g }}</option></select>
            <button type="button" class="btn-secondary px-2.5" title="New group" @click="newGroup"><FolderPlus class="h-4 w-4" /></button>
          </div>
        </div>
        <div><label class="label">Unit (UOM)</label><select v-model="editing.stock_uom" class="input" :disabled="!!editing.is_existing"><option v-for="u in masters.uoms" :key="u">{{ u }}</option></select></div>
        <div v-if="editing.has_variants"><label class="label">Price for new variants</label><input v-model="editing.variant_rate" type="number" step="any" min="0" class="input" placeholder="Can be changed per variant" /></div>
        <div v-if="!editing.has_variants && s.seeCost"><label class="label">Buying price <CostEye /></label><input v-model="editing.buying_rate" type="number" step="any" min="0" class="input" :class="{ 'cost-mask': !ui.showCost }" /></div>
        <div v-else-if="!editing.has_variants"><label class="label">Buying price</label><input v-model="editing.buying_rate" type="number" step="any" min="0" class="input" :placeholder="editing.is_existing ? 'Hidden · type a new price to change it' : 'What you pay the supplier'" /></div>
        <div v-if="!editing.has_variants">
          <label class="label">Selling price <span v-if="margin(editing) && ui.showCost && s.seeCost" class="normal-case text-emerald-700">· margin {{ margin(editing) }}%</span></label>
          <input v-model="editing.selling_rate" type="number" step="any" min="0" class="input" />
        </div>
        <div v-if="!editing.is_existing && editing.is_stock_item && !editing.has_variants"><label class="label">Opening stock qty</label><input v-model="editing.opening_qty" type="number" step="any" min="0" class="input" placeholder="0" /></div>
        <div class="flex items-end gap-5 pb-2 text-sm">
          <label class="flex items-center gap-2"><input v-model="editing.is_stock_item" type="checkbox" :true-value="1" :false-value="0" :disabled="!!editing.is_existing" /> Maintain stock</label>
          <label v-if="editing.is_existing" class="flex items-center gap-2"><input v-model="editing.disabled" type="checkbox" :true-value="1" :false-value="0" /> Disabled</label>
        </div>
        <div class="sm:col-span-2"><label class="label">Description</label><textarea v-model="editing.description" rows="2" class="input" /></div>
        <button type="submit" class="hidden" />
      </form>
      <template #footer>
        <button class="btn-secondary" @click="editing = null">Cancel</button>
        <button v-if="!editing.is_existing && !editing.has_variants" class="btn-secondary" :disabled="saving" @click="save(true)">Save &amp; add another</button>
        <button v-if="!editing.has_variants && canLabels" class="btn-secondary" :disabled="saving" title="Save, then open the label screen with this item" @click="save(false, true)"><Printer class="h-4 w-4" /> Save &amp; print label</button>
        <button class="btn-primary" :disabled="saving || (editing.has_variants && !editing.attributes.length)" @click="save(false)">
          <Loader2 v-if="saving" class="h-4 w-4 animate-spin" /> {{ editing.has_variants && !editing.is_existing ? 'Save & create variants' : 'Save' }}
        </button>
      </template>
    </Modal>
    <VariantManager v-if="variantsOf" :template="variantsOf" @close="variantsOf = null; load()" @edit="editVariant" @changed="load()" />
  </div>
</template>
