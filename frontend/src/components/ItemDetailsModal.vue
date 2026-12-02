<script setup>
// Item details like ERPNext POS: opened from a cart line (edit) or the "i" on an item card (view / add).
import { ref, computed, onMounted } from 'vue'
import { api } from '@/api'
import { useSession } from '@/stores/session'
import { money, qty, fmtDate } from '@/utils/format'
import { toastError } from '@/stores/toast'
import Modal from './Modal.vue'
import { Loader2, Trash2, Package, Barcode } from 'lucide-vue-next'

const props = defineProps({
  itemCode: { type: String, required: true },
  line: { type: Object, default: null }, // cart line when editing
})
const emit = defineEmits(['close', 'apply', 'remove', 'add'])
const s = useSession()
const P = computed(() => s.profile)

const d = ref(null)
const form = ref({ qty: 1, uom: '', rate: 0, discount_percentage: 0, batch_no: '', serial_no: '' })
const rateTouched = ref(false)

onMounted(async () => {
  try {
    d.value = await api.itemDetails(P.value.name, props.itemCode)
    const l = props.line
    form.value = l
      ? { qty: l.qty, uom: l.uom, rate: l.rate, discount_percentage: l.discount_percentage || 0, batch_no: l.batch_no || '', serial_no: l.serial_no || '' }
      : { qty: 1, uom: d.value.stock_uom, rate: d.value.rate, discount_percentage: 0, batch_no: d.value.batches[0]?.batch_no || '', serial_no: '' }
    rateTouched.value = !!(l && l.rateEdited)
  } catch (e) { toastError(e); emit('close') }
})

const uomRow = computed(() => d.value?.uoms.find((u) => u.uom === form.value.uom) || { conversion_factor: 1, rate: d.value?.rate })
function onUom() {
  if (!rateTouched.value) form.value.rate = uomRow.value.rate
}
const stockQty = computed(() => Number(form.value.qty || 0) * Number(uomRow.value.conversion_factor || 1))
const lineTotal = computed(() => Number(form.value.qty || 0) * Number(form.value.rate || 0) * (1 - Number(form.value.discount_percentage || 0) / 100))
const batchQty = computed(() => d.value?.batches.find((b) => b.batch_no === form.value.batch_no)?.qty ?? null)
const serialCount = computed(() => form.value.serial_no.split(/[\n,]/).map((x) => x.trim()).filter(Boolean).length)

function payload() {
  const u = uomRow.value
  return {
    item_code: d.value.item_code, item_name: d.value.item_name, image: d.value.image,
    stock_uom: d.value.stock_uom, uoms: d.value.uoms, uom: form.value.uom, conversion_factor: u.conversion_factor,
    qty: Number(form.value.qty || 0), rate: Number(form.value.rate || 0), list_rate: Number(u.rate || 0),
    rateEdited: rateTouched.value && Number(form.value.rate) !== Number(u.rate) ? 1 : 0,
    discount_percentage: Number(form.value.discount_percentage || 0),
    actual_qty: d.value.actual_qty, is_stock_item: d.value.is_stock_item,
    has_batch_no: d.value.has_batch_no, has_serial_no: d.value.has_serial_no,
    batch_no: d.value.has_batch_no ? form.value.batch_no : '', serial_no: d.value.has_serial_no ? form.value.serial_no : '',
  }
}
</script>

<template>
  <Modal :title="d ? d.item_name : 'Item'" size="lg" @close="emit('close')">
    <div v-if="!d" class="flex justify-center p-10"><Loader2 class="h-6 w-6 animate-spin text-slate-400" /></div>
    <div v-else class="grid gap-5 md:grid-cols-[13rem_1fr]">
      <div>
        <div class="force-light flex aspect-square items-center justify-center overflow-hidden rounded-xl bg-white ring-1 ring-slate-200">
          <img v-if="d.image" :src="d.image" class="h-full w-full object-contain" alt="" />
          <Package v-else class="h-14 w-14 text-slate-300" />
        </div>
        <dl class="mt-3 space-y-1 text-xs text-slate-500">
          <div><dt class="inline">Code: </dt><dd class="inline font-medium text-slate-700">{{ d.item_code }}</dd></div>
          <div><dt class="inline">Group: </dt><dd class="inline font-medium text-slate-700">{{ d.item_group }}</dd></div>
          <div v-if="d.brand"><dt class="inline">Brand: </dt><dd class="inline font-medium text-slate-700">{{ d.brand }}</dd></div>
          <div v-for="b in d.barcodes" :key="b" class="flex items-center gap-1 font-mono"><Barcode class="h-3 w-3" />{{ b }}</div>
        </dl>
        <p v-if="d.description" class="mt-2 text-xs text-slate-600">{{ d.description }}</p>
      </div>

      <div class="min-w-0 space-y-4">
        <div class="grid grid-cols-3 gap-2 text-center">
          <div class="rounded-lg bg-brand-50 p-2"><div class="text-[11px] text-brand-700">Price / {{ d.stock_uom }}</div><div class="font-bold text-brand-800">{{ money(d.rate) }}</div></div>
          <div class="rounded-lg bg-slate-50 p-2"><div class="text-[11px] text-slate-500">In {{ d.warehouse }}</div><div class="font-bold" :class="d.actual_qty <= 0 && d.is_stock_item ? 'text-rose-600' : ''">{{ d.is_stock_item ? qty(d.actual_qty) : '—' }}</div></div>
          <div class="rounded-lg bg-slate-50 p-2"><div class="text-[11px] text-slate-500">UOMs</div><div class="font-bold">{{ d.uoms.length }}</div></div>
        </div>

        <!-- editable line -->
        <div class="grid gap-3 rounded-xl bg-slate-50 p-3 sm:grid-cols-2">
          <div><label class="label">Quantity</label><input v-model.number="form.qty" type="number" min="0" step="any" class="input text-right" autofocus @focus="$event.target.select()" /></div>
          <div>
            <label class="label">Unit</label>
            <select v-model="form.uom" class="input" @change="onUom">
              <option v-for="u in d.uoms" :key="u.uom" :value="u.uom">{{ u.uom }}{{ u.conversion_factor !== 1 ? ` (${u.conversion_factor} ${d.stock_uom})` : '' }} · {{ money(u.rate) }}</option>
            </select>
          </div>
          <div><label class="label">Rate</label><input v-model.number="form.rate" type="number" min="0" step="any" class="input text-right" :disabled="!P.allow_rate_change" @input="rateTouched = true" /></div>
          <div><label class="label">Discount %</label><input v-model.number="form.discount_percentage" type="number" min="0" max="100" step="any" class="input text-right" :disabled="!P.allow_discount_change" /></div>
          <div v-if="d.has_batch_no" class="sm:col-span-2">
            <label class="label">Batch</label>
            <select v-model="form.batch_no" class="input">
              <option v-if="!d.batches.length" value="">No batch in stock</option>
              <option v-for="b in d.batches" :key="b.batch_no" :value="b.batch_no">{{ b.batch_no }} · {{ qty(b.qty) }} in stock{{ b.expiry_date ? ' · exp ' + fmtDate(b.expiry_date) : '' }}</option>
            </select>
            <p v-if="batchQty !== null && stockQty > batchQty" class="mt-1 text-xs text-rose-600">This batch has only {{ qty(batchQty) }}.</p>
          </div>
          <div v-if="d.has_serial_no" class="sm:col-span-2">
            <label class="label">Serial numbers ({{ serialCount }} / {{ qty(stockQty) }})</label>
            <textarea v-model="form.serial_no" rows="2" class="input font-mono" placeholder="One per line or comma separated" />
          </div>
          <div class="flex items-center justify-between text-sm sm:col-span-2">
            <span class="text-slate-500">{{ form.uom !== d.stock_uom ? `= ${qty(stockQty)} ${d.stock_uom}` : '' }}</span>
            <span class="text-lg font-bold">{{ money(lineTotal) }}</span>
          </div>
        </div>

        <!-- stock in other warehouses -->
        <div v-if="d.stock.length">
          <h4 class="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-500">Stock by warehouse</h4>
          <table class="table">
            <thead><tr><th>Warehouse</th><th class="text-right">In stock</th><th class="text-right">Reserved</th><th class="text-right">Ordered</th></tr></thead>
            <tbody>
              <tr v-for="w in d.stock" :key="w.warehouse" :class="w.warehouse === d.warehouse ? 'font-medium' : ''">
                <td>{{ w.warehouse }}</td><td class="text-right">{{ qty(w.actual_qty) }}</td><td class="text-right">{{ qty(w.reserved_qty) }}</td><td class="text-right">{{ qty(w.ordered_qty) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
    <template #footer>
      <button v-if="line" class="btn-secondary mr-auto text-rose-600" @click="emit('remove')"><Trash2 class="h-4 w-4" /> Remove</button>
      <button class="btn-secondary" @click="emit('close')">Cancel</button>
      <button v-if="line" class="btn-primary" :disabled="!d || !form.qty" @click="emit('apply', payload())">Update line</button>
      <button v-else class="btn-primary" :disabled="!d || !form.qty" @click="emit('add', payload())">Add to cart</button>
    </template>
  </Modal>
</template>
