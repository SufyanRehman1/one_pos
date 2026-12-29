<script setup>
import Cost from '@/components/Cost.vue'
import CostEye from '@/components/CostEye.vue'
import { ui } from '@/stores/ui'
import { ref, computed, onMounted, watch } from 'vue'
import { api } from '@/api'
import { useSession } from '@/stores/session'
import { money, qty, fmtDate, today, debounce } from '@/utils/format'
import { toast, toastError } from '@/stores/toast'
import Modal from '@/components/Modal.vue'
import PartyPicker from '@/components/PartyPicker.vue'
import ItemSearch from '@/components/ItemSearch.vue'
import { Trash2, Loader2, PackageCheck, FileText, Search, Truck } from 'lucide-vue-next'

const s = useSession()
const tab = ref('new')
const warehouses = ref([])
const modes = ref([])

onMounted(async () => {
  try {
    ;[warehouses.value, modes.value] = await Promise.all([api.warehouses(s.profileName), api.paymentModes(s.profileName)])
    if (!form.value.mode_of_payment) form.value.mode_of_payment = modes.value.find((m) => /cash/i.test(m)) || modes.value[0] || ''
  } catch (e) { toastError(e) }
})

// ---------------------------------------------------------------- new purchase / PO form
function blankForm() {
  return { kind: 'bill', supplier: null, warehouse: s.profile.warehouse, bill_no: '', bill_date: today(), schedule_date: '', remarks: '', items: [], paid_now: false, paid_amount: 0, mode_of_payment: modes.value.find((m) => /cash/i.test(m)) || modes.value[0] || '', update_buying_price: true }
}
const form = ref(blankForm())
const saving = ref(false)

async function addItem(it) {
  const row = form.value.items.find((x) => x.item_code === it.item_code)
  if (row) { row.qty = Number(row.qty) + 1; return }
  const r = { item_code: it.item_code, item_name: it.item_name, uom: it.stock_uom, qty: 1, rate: Number(it.buying_rate) || Number(it.valuation_rate) || 0, selling_rate: Number(it.selling_rate) || '', old_selling: Number(it.selling_rate) || 0, actual_qty: it.stock_qty }
  form.value.items.push(r)
  try {
    const info = await api.buyingInfo(s.profileName, it.item_code)
    if (info.rate) r.rate = info.rate
    r.actual_qty = info.actual_qty
  } catch { /* keep defaults */ }
}
const total = computed(() => form.value.items.reduce((a, r) => a + Number(r.qty || 0) * Number(r.rate || 0), 0))
watch(() => form.value.paid_now, (v) => { if (v) form.value.paid_amount = Number(total.value.toFixed(2)) })
watch(total, (t) => { if (form.value.paid_now) form.value.paid_amount = Number(t.toFixed(2)) })
function lineMargin(r) { const sp = Number(r.selling_rate), c = Number(r.rate); return sp && c ? (((sp - c) / sp) * 100).toFixed(1) : null }

async function save() {
  if (!form.value.supplier) return toast('Select a supplier', 'error')
  if (!form.value.items.length) return toast('Add items', 'error')
  saving.value = true
  try {
    const f = form.value
    const items = f.items.map((r) => ({ item_code: r.item_code, qty: r.qty, rate: r.rate, selling_rate: Number(r.selling_rate) !== r.old_selling ? r.selling_rate : null }))
    if (f.kind === 'bill') {
      const r = await api.createPurchase(s.profileName, {
        supplier: f.supplier.name, warehouse: f.warehouse, bill_no: f.bill_no, bill_date: f.bill_date, remarks: f.remarks, items,
        paid_amount: f.paid_now ? f.paid_amount : 0, mode_of_payment: f.mode_of_payment, update_buying_price: f.update_buying_price ? 1 : 0,
      })
      toast(`Purchase ${r.name} saved. Stock updated.${r.outstanding_amount > 0 ? ` Payable: ${money(r.outstanding_amount)}` : ''}`)
    } else {
      const r = await api.createPO(s.profileName, { supplier: f.supplier.name, warehouse: f.warehouse, schedule_date: f.schedule_date, remarks: f.remarks, items })
      toast(`Purchase order ${r.name} created`)
    }
    form.value = { ...blankForm(), kind: f.kind }
  } catch (e) { toastError(e) } finally { saving.value = false }
}

// ---------------------------------------------------------------- purchase orders
const pos = ref([])
const pendingOnly = ref(true)
const loadingPO = ref(false)
const po = ref(null)
const receiveForm = ref({ bill_no: '', paid_amount: 0, paid_now: false, mode_of_payment: '' })
async function loadPOs() {
  loadingPO.value = true
  try { pos.value = await api.listPOs({ profile: s.profileName, pending_only: pendingOnly.value ? 1 : 0 }) } catch (e) { toastError(e) } finally { loadingPO.value = false }
}
watch(pendingOnly, loadPOs)
async function openPO(name) {
  try {
    po.value = await api.getPO(s.profileName, name)
    receiveForm.value = { bill_no: '', paid_amount: 0, paid_now: false, mode_of_payment: modes.value.find((m) => /cash/i.test(m)) || modes.value[0] || '' }
  } catch (e) { toastError(e) }
}
async function receive() {
  saving.value = true
  try {
    const f = receiveForm.value
    const r = await api.receivePO({ profile: s.profileName, name: po.value.name, bill_no: f.bill_no, paid_amount: f.paid_now ? f.paid_amount : 0, mode_of_payment: f.mode_of_payment })
    toast(`Received and billed: ${r.name}`)
    po.value = null
    loadPOs()
  } catch (e) { toastError(e) } finally { saving.value = false }
}

// ---------------------------------------------------------------- history
const bills = ref([])
const bq = ref('')
const loadingBills = ref(false)
async function loadBills() {
  loadingBills.value = true
  try { bills.value = await api.purchases({ profile: s.profileName, search: bq.value }) } catch (e) { toastError(e) } finally { loadingBills.value = false }
}
watch(bq, debounce(loadBills, 300))
watch(tab, (t) => { if (t === 'orders') loadPOs(); if (t === 'history') loadBills() })
</script>

<template>
  <div class="page-wrap">
    <div class="mb-4 flex items-center justify-between gap-3">
    <div class="flex gap-1 self-start rounded-xl bg-white p-1 ring-1 ring-slate-200 w-fit">
      <button :class="tab === 'new' ? 'tab-active' : 'tab'" @click="tab = 'new'">New purchase</button>
      <button :class="tab === 'orders' ? 'tab-active' : 'tab'" @click="tab = 'orders'">Purchase orders</button>
      <button :class="tab === 'history' ? 'tab-active' : 'tab'" @click="tab = 'history'">Purchase bills</button>
    </div>
    <CostEye label />
    </div>

    <!-- NEW -->
    <div v-if="tab === 'new'" class="grid gap-4 xl:grid-cols-3">
      <div class="card p-5 xl:col-span-2">
        <div class="mb-4 flex gap-4 text-sm">
          <label class="flex items-center gap-2"><input v-model="form.kind" type="radio" value="bill" /> <b>Purchase bill</b> <span class="text-slate-500">(stock in now)</span></label>
          <label class="flex items-center gap-2"><input v-model="form.kind" type="radio" value="order" /> <b>Purchase order</b> <span class="text-slate-500">(receive later)</span></label>
        </div>
        <div class="mb-4"><label class="label">Add item</label><ItemSearch @pick="addItem" /></div>
        <div class="overflow-x-auto">
          <table class="table">
            <thead><tr><th>Item</th><th class="w-28 text-right">Qty</th><th class="w-32 text-right whitespace-nowrap">Buying rate <CostEye /></th><th class="text-right">Amount</th><th class="w-32 text-right">New selling</th><th></th></tr></thead>
            <tbody>
              <tr v-for="(r, i) in form.items" :key="r.item_code">
                <td><div class="font-medium">{{ r.item_name }}</div><div class="text-xs text-slate-500">{{ r.item_code }} · stock {{ qty(r.actual_qty) }}</div></td>
                <td><input v-model.number="r.qty" type="number" min="0" step="any" class="input py-1 text-right" /></td>
                <td><input v-model.number="r.rate" type="number" min="0" step="any" class="input py-1 text-right" :class="{ 'cost-mask': !ui.showCost }" /></td>
                <td class="text-right font-medium"><Cost :value="r.qty * r.rate" zero /></td>
                <td>
                  <input v-model="r.selling_rate" type="number" min="0" step="any" class="input py-1 text-right" />
                  <div v-if="lineMargin(r) && ui.showCost" class="mt-0.5 text-right text-[11px]" :class="lineMargin(r) < 0 ? 'text-rose-600' : 'text-emerald-700'">margin {{ lineMargin(r) }}%</div>
                </td>
                <td class="text-right"><button class="btn-ghost p-1.5 text-rose-600" @click="form.items.splice(i, 1)"><Trash2 class="h-4 w-4" /></button></td>
              </tr>
              <tr v-if="!form.items.length"><td colspan="6" class="py-8 text-center text-slate-400"><Truck class="mx-auto mb-2 h-8 w-8" />Search or scan items to add them to this purchase</td></tr>
            </tbody>
          </table>
        </div>
      </div>

      <div class="card h-fit space-y-3 p-5">
        <div><label class="label">Supplier *</label><PartyPicker v-model="form.supplier" type="supplier" placeholder="Search supplier" /></div>
        <div><label class="label">Warehouse</label><select v-model="form.warehouse" class="input"><option v-for="w in warehouses" :key="w">{{ w }}</option></select></div>
        <template v-if="form.kind === 'bill'">
          <div class="grid grid-cols-2 gap-3">
            <div><label class="label">Supplier bill no.</label><input v-model="form.bill_no" class="input" /></div>
            <div><label class="label">Bill date</label><input v-model="form.bill_date" type="date" class="input" /></div>
          </div>
        </template>
        <div v-else><label class="label">Expected delivery</label><input v-model="form.schedule_date" type="date" class="input" /></div>
        <div><label class="label">Remarks</label><input v-model="form.remarks" class="input" /></div>
        <div class="flex items-center justify-between border-t border-slate-100 pt-3 text-lg font-bold"><span>Total</span><span><Cost :value="total" zero /></span></div>
        <p class="text-xs text-slate-500">Taxes from the supplier's tax template (if any) are added by ERPNext.</p>
        <template v-if="form.kind === 'bill'">
          <label class="flex items-center gap-2 text-sm"><input v-model="form.paid_now" type="checkbox" /> Paid to supplier now</label>
          <div v-if="form.paid_now" class="grid grid-cols-2 gap-3">
            <div><label class="label">Amount</label><input v-model.number="form.paid_amount" type="number" step="any" min="0" class="input" :class="{ 'cost-mask': !ui.showCost }" /></div>
            <div><label class="label">Paid via</label><select v-model="form.mode_of_payment" class="input"><option v-for="m in modes" :key="m">{{ m }}</option></select></div>
          </div>
          <label class="flex items-center gap-2 text-sm"><input v-model="form.update_buying_price" type="checkbox" /> Save rates as buying price</label>
        </template>
        <button class="btn-primary h-11 w-full text-base" :disabled="saving" @click="save">
          <Loader2 v-if="saving" class="h-4 w-4 animate-spin" />{{ form.kind === 'bill' ? 'Save purchase & add stock' : 'Create purchase order' }}
        </button>
      </div>
    </div>

    <!-- ORDERS -->
    <div v-else-if="tab === 'orders'">
      <label class="mb-3 flex items-center gap-2 text-sm text-slate-600"><input v-model="pendingOnly" type="checkbox" /> Pending only</label>
      <div class="card overflow-x-auto">
        <table class="table">
          <thead><tr><th>Order</th><th>Supplier</th><th>Date</th><th>Expected</th><th class="text-right">Total</th><th class="text-right">Received</th><th>Status</th></tr></thead>
          <tbody>
            <tr v-for="r in pos" :key="r.name" class="cursor-pointer" @click="openPO(r.name)">
              <td class="font-medium text-brand-700">{{ r.name }}</td><td>{{ r.supplier_name }}</td>
              <td>{{ fmtDate(r.transaction_date) }}</td><td>{{ fmtDate(r.schedule_date) }}</td>
              <td class="text-right"><Cost :value="r.grand_total" zero /></td>
              <td class="text-right">{{ Math.round(r.per_received) }}%</td>
              <td><span class="badge bg-slate-100 text-slate-700">{{ r.status }}</span></td>
            </tr>
            <tr v-if="!pos.length && !loadingPO"><td colspan="7" class="py-10 text-center text-slate-400">No purchase orders</td></tr>
          </tbody>
        </table>
        <div v-if="loadingPO" class="flex justify-center p-4"><Loader2 class="h-5 w-5 animate-spin text-slate-400" /></div>
      </div>
    </div>

    <!-- HISTORY -->
    <div v-else>
      <div class="relative mb-3 max-w-md">
        <Search class="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
        <input v-model="bq" class="input pl-9" placeholder="Bill, supplier or supplier bill no." />
      </div>
      <div class="card overflow-x-auto">
        <table class="table">
          <thead><tr><th>Bill</th><th>Supplier</th><th>Date</th><th>Supplier bill</th><th class="text-right">Total</th><th class="text-right">Payable</th><th>Status</th></tr></thead>
          <tbody>
            <tr v-for="r in bills" :key="r.name">
              <td class="font-medium"><a :href="`/app/purchase-invoice/${r.name}`" target="_blank" class="text-brand-700 hover:underline">{{ r.name }}</a></td>
              <td>{{ r.supplier_name }}</td><td>{{ fmtDate(r.posting_date) }}</td><td>{{ r.bill_no || '—' }}</td>
              <td class="text-right"><Cost :value="r.grand_total" zero /></td>
              <td class="text-right" :class="r.outstanding_amount > 0 ? 'text-amber-700' : 'text-slate-400'"><Cost :value="r.outstanding_amount" zero /></td>
              <td><span class="badge" :class="r.status === 'Paid' ? 'bg-emerald-100 text-emerald-700' : 'bg-amber-100 text-amber-700'">{{ r.status }}</span></td>
            </tr>
            <tr v-if="!bills.length && !loadingBills"><td colspan="7" class="py-10 text-center text-slate-400">No purchase bills</td></tr>
          </tbody>
        </table>
        <div v-if="loadingBills" class="flex justify-center p-4"><Loader2 class="h-5 w-5 animate-spin text-slate-400" /></div>
      </div>
    </div>

    <Modal v-if="po" :title="`${po.name} · ${po.supplier_name}`" size="lg" @close="po = null">
      <table class="table mb-4">
        <thead><tr><th>Item</th><th class="text-right">Ordered</th><th class="text-right">Received</th><th class="text-right">Pending</th><th class="text-right">Rate</th></tr></thead>
        <tbody>
          <tr v-for="d in po.items" :key="d.item_code">
            <td>{{ d.item_name }}</td><td class="text-right">{{ qty(d.qty) }}</td><td class="text-right">{{ qty(d.received_qty) }}</td>
            <td class="text-right font-semibold">{{ qty(d.pending_qty) }}</td><td class="text-right"><Cost :value="d.rate" /></td>
          </tr>
        </tbody>
      </table>
      <div v-if="po.items.some((d) => d.pending_qty > 0)" class="grid gap-3 rounded-lg bg-slate-50 p-4 sm:grid-cols-3">
        <div><label class="label">Supplier bill no.</label><input v-model="receiveForm.bill_no" class="input" /></div>
        <div class="flex items-end pb-2"><label class="flex items-center gap-2 text-sm"><input v-model="receiveForm.paid_now" type="checkbox" /> Paid now</label></div>
        <div v-if="receiveForm.paid_now" class="grid grid-cols-2 gap-2 sm:col-span-3">
          <input v-model.number="receiveForm.paid_amount" type="number" step="any" class="input" placeholder="Amount" />
          <select v-model="receiveForm.mode_of_payment" class="input"><option v-for="m in modes" :key="m">{{ m }}</option></select>
        </div>
      </div>
      <template #footer>
        <button class="btn-secondary" @click="po = null">Close</button>
        <a :href="`/app/purchase-order/${po.name}`" target="_blank" class="btn-secondary"><FileText class="h-4 w-4" /> Open in desk</a>
        <button v-if="po.items.some((d) => d.pending_qty > 0)" class="btn-primary" :disabled="saving" @click="receive">
          <Loader2 v-if="saving" class="h-4 w-4 animate-spin" /><PackageCheck v-else class="h-4 w-4" /> Receive all pending &amp; bill
        </button>
      </template>
    </Modal>
  </div>
</template>
