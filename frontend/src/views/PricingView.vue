<script setup>
import Cost from '@/components/Cost.vue'
import CostEye from '@/components/CostEye.vue'
import { ui } from '@/stores/ui'
import { ref, computed, onMounted, watch } from 'vue'
import { api } from '@/api'
import { useSession } from '@/stores/session'
import { money, debounce, downloadCSV } from '@/utils/format'
import { toast, toastError } from '@/stores/toast'
import Modal from '@/components/Modal.vue'
import { Search, Save, Loader2, TrendingUp, Download, Undo2 } from 'lucide-vue-next'

const s = useSession()
const rows = ref([])
const original = ref({})
const loading = ref(false)
const saving = ref(false)
const q = ref('')
const group = ref('')
const groups = ref([])
const bulk = ref(null)

async function load() {
  loading.value = true
  try {
    const r = await api.listItems({ profile: s.profileName, search: q.value, item_group: group.value, page_length: 500 })
    rows.value = r.map((x) => ({ ...x, selling_rate: Number(x.selling_rate) || '', buying_rate: Number(x.buying_rate) || '' }))
    original.value = Object.fromEntries(rows.value.map((x) => [x.item_code, { s: x.selling_rate, b: x.buying_rate }]))
  } catch (e) { toastError(e) } finally { loading.value = false }
}
watch(q, debounce(load, 300))
watch(group, load)
onMounted(async () => {
  load()
  try { groups.value = (await api.masters()).item_groups } catch (e) { toastError(e) }
})

const changed = computed(() => rows.value.filter((r) => {
  const o = original.value[r.item_code]
  return o && (String(o.s) !== String(r.selling_rate) || String(o.b) !== String(r.buying_rate))
}))
function isChanged(r) { return changed.value.includes(r) }
function margin(r) {
  const sr = Number(r.selling_rate), br = Number(r.buying_rate || r.valuation_rate)
  return sr && br ? ((sr - br) / sr) * 100 : null
}
function reset() { rows.value.forEach((r) => { const o = original.value[r.item_code]; r.selling_rate = o.s; r.buying_rate = o.b }) }

async function saveAll() {
  saving.value = true
  try {
    const payload = changed.value.map((r) => {
      const o = original.value[r.item_code]
      return {
        item_code: r.item_code,
        selling_rate: String(o.s) !== String(r.selling_rate) ? r.selling_rate : null,
        buying_rate: String(o.b) !== String(r.buying_rate) ? r.buying_rate : null,
      }
    })
    const res = await api.updatePrices(s.profileName, payload)
    toast(`${res.updated} prices updated`)
    load()
  } catch (e) { toastError(e) } finally { saving.value = false }
}

function openBulk() { bulk.value = { item_group: group.value, percent: 10, based_on: 'selling' } }
async function runBulk() {
  saving.value = true
  try {
    const r = await api.bulkPrice({ profile: s.profileName, ...bulk.value })
    toast(`${r.updated} selling prices changed`)
    bulk.value = null
    load()
  } catch (e) { toastError(e) } finally { saving.value = false }
}
function exportCSV() {
  downloadCSV('price-list.csv', rows.value, [
    { key: 'item_code', label: 'Item Code' }, { key: 'item_name', label: 'Item Name' }, { key: 'item_group', label: 'Group' },
    ...(s.seeCost ? [{ key: 'buying_rate', label: `Buying (${s.profile.buying_price_list || ''})` }] : []), { key: 'selling_rate', label: `Selling (${s.profile.selling_price_list})` },
  ])
}
</script>

<template>
  <div class="page-wrap flex h-full flex-col">
    <div class="mb-3 flex flex-wrap items-center gap-3">
      <div class="relative min-w-60 flex-1">
        <Search class="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
        <input v-model="q" class="input pl-9" placeholder="Search items" />
      </div>
      <select v-model="group" class="input w-48"><option value="">All groups</option><option v-for="g in groups" :key="g">{{ g }}</option></select>
      <button class="btn-secondary" @click="exportCSV"><Download class="h-4 w-4" /> CSV</button>
      <button class="btn-secondary" @click="openBulk"><TrendingUp class="h-4 w-4" /> Bulk change</button>
    </div>
    <p class="mb-3 text-xs text-slate-500">
      Selling price list: <b>{{ s.profile.selling_price_list }}</b> · Buying price list: <b>{{ s.profile.buying_price_list || 'not set' }}</b>.
      Edit prices in the grid, then save all at once.
    </p>

    <div class="card min-h-0 flex-1 overflow-auto">
      <table class="table">
        <thead class="sticky top-0 z-10"><tr><th>Item</th><th>Group</th><th v-if="s.seeCost" class="text-right whitespace-nowrap">Cost (valuation) <CostEye /></th><th v-if="s.seeCost" class="w-40 text-right">Buying</th><th class="w-40 text-right">Selling</th><th v-if="s.seeCost" class="text-right">Margin</th></tr></thead>
        <tbody>
          <tr v-for="r in rows" :key="r.item_code" :class="isChanged(r) ? '!bg-amber-50' : ''">
            <td><div class="font-medium">{{ r.item_name }}</div><div class="text-xs text-slate-500">{{ r.item_code }}</div></td>
            <td class="text-slate-500">{{ r.item_group }}</td>
            <td v-if="s.seeCost" class="text-right text-slate-500"><Cost :value="r.valuation_rate" /></td>
            <td v-if="s.seeCost"><input v-model="r.buying_rate" type="number" step="any" min="0" class="input py-1 text-right" :class="{ 'cost-mask': !ui.showCost }" :disabled="!s.profile.buying_price_list" /></td>
            <td><input v-model="r.selling_rate" type="number" step="any" min="0" class="input py-1 text-right font-medium" /></td>
            <td v-if="s.seeCost" class="text-right" :class="margin(r) == null ? 'text-slate-300' : margin(r) < 0 ? 'text-rose-600' : 'text-emerald-700'"><Cost :value="margin(r) == null ? null : margin(r).toFixed(1)" percent /></td>
          </tr>
          <tr v-if="!rows.length && !loading"><td colspan="6" class="py-10 text-center text-slate-400">No items</td></tr>
        </tbody>
      </table>
      <div v-if="loading" class="flex justify-center p-4"><Loader2 class="h-5 w-5 animate-spin text-slate-400" /></div>
    </div>

    <div v-if="changed.length" class="mt-3 flex items-center justify-between rounded-xl bg-slate-900 px-4 py-3 text-white">
      <span class="text-sm">{{ changed.length }} item(s) changed</span>
      <div class="flex gap-2">
        <button class="btn bg-slate-700 text-white hover:bg-slate-600" @click="reset"><Undo2 class="h-4 w-4" /> Discard</button>
        <button class="btn-primary" :disabled="saving" @click="saveAll"><Loader2 v-if="saving" class="h-4 w-4 animate-spin" /><Save v-else class="h-4 w-4" /> Save prices</button>
      </div>
    </div>

    <Modal v-if="bulk" title="Bulk change selling prices" size="sm" @close="bulk = null">
      <div class="space-y-3">
        <div><label class="label">Item group</label><select v-model="bulk.item_group" class="input"><option value="">All items</option><option v-for="g in groups" :key="g">{{ g }}</option></select></div>
        <div>
          <label class="label">Method</label>
          <select v-model="bulk.based_on" class="input">
            <option value="selling">Change current selling price by %</option>
            <option v-if="s.seeCost" value="buying">Set selling = buying price + markup %</option>
          </select>
        </div>
        <div><label class="label">{{ bulk.based_on === 'buying' ? 'Markup %' : 'Change % (use minus to reduce)' }}</label><input v-model.number="bulk.percent" type="number" step="any" class="input" /></div>
        <p class="text-xs text-slate-500">
          Example: a selling price of 100 becomes {{ bulk.based_on === 'buying' ? 'buying × ' + (1 + bulk.percent / 100).toFixed(2) : (100 * (1 + bulk.percent / 100)).toFixed(2) }}.
        </p>
      </div>
      <template #footer>
        <button class="btn-secondary" @click="bulk = null">Cancel</button>
        <button class="btn-primary" :disabled="saving" @click="runBulk">Apply</button>
      </template>
    </Modal>
  </div>
</template>
