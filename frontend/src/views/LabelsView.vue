<script setup>
import { printLabels } from '@/utils/print'
// Barcode label printing: thermal label rolls (one label per page) or A4 sticker sheets.
import { ref, computed, onMounted, watch, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import JsBarcode from 'jsbarcode'
import { api } from '@/api'
import { useSession } from '@/stores/session'
import { money } from '@/utils/format'
import { toast, toastError } from '@/stores/toast'
import ItemSearch from '@/components/ItemSearch.vue'
import { Printer, Trash2, Wand2, Loader2, AlertTriangle } from 'lucide-vue-next'

const s = useSession()
const route = useRoute()
const rows = ref([]) // {item_code, item_name, rate, barcode, copies}
const loading = ref(false)
const generating = ref(false)

const SIZES = {
  '38x25': { label: '38 × 25 mm label roll', w: 38, h: 25, sheet: false },
  '50x25': { label: '50 × 25 mm label roll', w: 50, h: 25, sheet: false },
  '50x30': { label: '50 × 30 mm label roll', w: 50, h: 30, sheet: false },
  '58x40': { label: '58 × 40 mm label roll', w: 58, h: 40, sheet: false },
  a4_24: { label: 'A4 sheet · 24 stickers (70 × 37 mm)', w: 70, h: 37, sheet: true, cols: 3, perPage: 24 },
  a4_40: { label: 'A4 sheet · 40 stickers (52.5 × 29.7 mm)', w: 52.5, h: 29.7, sheet: true, cols: 4, perPage: 40 },
}
const KEY = 'one_pos_label_settings'
const settings = ref({ size: s.settings.default_label_size || '38x25', style: 'retail', showName: true, showPrice: true, showShop: false, showCode: false, showAttrs: true })
try { Object.assign(settings.value, JSON.parse(localStorage.getItem(KEY) || '{}')) } catch { /* ignore */ }
watch(settings, (v) => { try { localStorage.setItem(KEY, JSON.stringify(v)) } catch { /* ignore */ } }, { deep: true })
const size = computed(() => SIZES[settings.value.size] || SIZES['38x25'])
// font scale: 1 for 25 mm high labels, bigger on taller labels
const scale = computed(() => Math.min(1.45, Math.max(1, size.value.h / 25)))
const currency = computed(() => String(s.profile.currency_symbol || 'Rs').replace('\u20a8', 'Rs'))
function amount(v) { return Number(v || 0).toLocaleString('en-PK', { maximumFractionDigits: 2 }) }

async function addCodes(codes) {
  const fresh = codes.filter((c) => c && !rows.value.some((r) => r.item_code === c))
  if (!fresh.length) return
  loading.value = true
  try {
    const data = await api.labelData(s.profileName, fresh)
    rows.value.push(...data.map((d) => ({ ...d, copies: 1 })))
  } catch (e) { toastError(e) } finally { loading.value = false }
}
onMounted(() => addCodes(String(route.query.items || '').split(',').filter(Boolean)))
function addItem(it) { addCodes([it.item_code]) }

const missing = computed(() => rows.value.filter((r) => !r.barcode))
async function generate() {
  generating.value = true
  try {
    const made = await api.generateBarcodes(missing.value.map((r) => r.item_code))
    rows.value.forEach((r) => { if (made[r.item_code]) r.barcode = made[r.item_code] })
    toast(`${Object.keys(made).length} barcode(s) created and saved on the items`)
  } catch (e) { toastError(e) } finally { generating.value = false }
}

// one entry per printed label
const labels = computed(() => rows.value.filter((r) => r.barcode).flatMap((r) => Array.from({ length: Math.max(0, Math.min(500, Number(r.copies) || 0)) }, (_, i) => ({ ...r, key: r.item_code + '-' + i }))))
const pages = computed(() => {
  if (!size.value.sheet) return labels.value.map((l) => [l])
  const out = []
  for (let i = 0; i < labels.value.length; i += size.value.perPage) out.push(labels.value.slice(i, i + size.value.perPage))
  return out
})

function format(code) {
  return /^\d{13}$/.test(code) ? 'EAN13' : /^\d{8}$/.test(code) ? 'EAN8' : /^\d{12}$/.test(code) ? 'UPC' : 'CODE128'
}
function drawAll() {
  // retail style: bars only (digits are printed as text below), stretched to the label width
  document.querySelectorAll('#labels-print svg[data-bars]').forEach((el) => {
    const code = el.dataset.bars
    try {
      JsBarcode(el, code, { format: format(code), margin: 0, displayValue: false, background: 'transparent', height: 60, width: 2, flat: true })
    } catch {
      JsBarcode(el, code, { format: 'CODE128', margin: 0, displayValue: false, height: 60, width: 2 })
    }
    const w = el.getAttribute('width'); const h = el.getAttribute('height')
    if (w && h) {
      el.setAttribute('viewBox', `0 0 ${parseFloat(w)} ${parseFloat(h)}`)
      el.removeAttribute('width'); el.removeAttribute('height')
      el.setAttribute('preserveAspectRatio', 'none')
    }
  })
  document.querySelectorAll('#labels-print svg[data-code]').forEach((el) => {
    const code = el.dataset.code
    const h = size.value.h
    try {
      JsBarcode(el, code, {
        format: format(code), margin: 0, displayValue: true, background: 'transparent',
        height: Math.max(18, h * 1.6), fontSize: h >= 35 ? 14 : 11, textMargin: 1, width: size.value.w >= 50 ? 1.6 : 1.2, flat: true,
      })
    } catch {
      JsBarcode(el, code, { format: 'CODE128', margin: 0, height: Math.max(18, h * 1.6), fontSize: 11, width: 1.2 })
    }
  })
}
// make the full item name fit: shrink the name, then put size / colour on one line, then shrink those
function fitLabels() {
  document.querySelectorAll('#labels-print .lbl-retail').forEach((el) => {
    const info = el.querySelector('.lbl-info')
    const title = el.querySelector('.lbl-title')
    const attrs = el.querySelector('.lbl-attrs')
    if (!info) return
    const k = scale.value
    if (title) title.style.fontSize = ''
    if (attrs) { attrs.classList.remove('lbl-attrs-inline'); attrs.querySelectorAll('.lbl-attr').forEach((a) => (a.style.fontSize = '')) }
    const over = () => info.scrollHeight > info.clientHeight + 0.5
    let t = 6.5 * k
    while (title && over() && t > 4.6 * k) { t -= 0.25; title.style.fontSize = `${t}pt` }
    if (attrs && over()) attrs.classList.add('lbl-attrs-inline')
    let a = 6 * k
    while (attrs && over() && a > 4.6 * k) { a -= 0.25; attrs.querySelectorAll('.lbl-attr').forEach((x) => (x.style.fontSize = `${a}pt`)) }
  })
}
watch([labels, settings], () => nextTick(() => { drawAll(); fitLabels() }), { deep: true })
onMounted(() => document.fonts?.ready?.then(() => nextTick(fitLabels)))

function print() {
  nextTick(() => printLabels(document.getElementById('labels-print'), size.value))
}
const sheetStyle = computed(() => size.value.sheet
  ? { display: 'grid', gridTemplateColumns: `repeat(${size.value.cols}, ${size.value.w}mm)`, width: `${size.value.cols * size.value.w}mm` }
  : {})
</script>

<template>
  <div class="page-wrap grid gap-4 xl:grid-cols-[24rem_1fr]">
    <div class="space-y-4 print:hidden">
      <div class="card space-y-3 p-4">
        <h2 class="font-semibold">Items</h2>
        <ItemSearch @pick="addItem" />
        <div v-if="loading" class="flex justify-center p-2"><Loader2 class="h-4 w-4 animate-spin text-slate-400" /></div>
        <table v-if="rows.length" class="table">
          <thead><tr><th>Item</th><th class="w-20 text-right">Copies</th><th></th></tr></thead>
          <tbody>
            <tr v-for="(r, i) in rows" :key="r.item_code">
              <td class="!whitespace-normal">
                <div class="font-medium">{{ r.item_name }}</div>
                <div class="font-mono text-xs" :class="r.barcode ? 'text-slate-500' : 'text-amber-600'">{{ r.barcode || 'no barcode' }}</div>
              </td>
              <td><input v-model.number="r.copies" type="number" min="0" max="500" class="input py-1 text-right" /></td>
              <td><button class="btn-ghost p-1.5 text-rose-600" @click="rows.splice(i, 1)"><Trash2 class="h-4 w-4" /></button></td>
            </tr>
          </tbody>
        </table>
        <p v-else class="text-sm text-slate-400">Search items above, or select items on the Items screen and click "Labels".</p>
        <div v-if="missing.length" class="rounded-lg bg-amber-50 p-3 text-sm text-amber-800">
          <div class="mb-2 flex items-center gap-1.5"><AlertTriangle class="h-4 w-4" /> {{ missing.length }} item(s) have no barcode.</div>
          <button class="btn-secondary py-1.5" :disabled="generating" @click="generate"><Wand2 class="h-4 w-4" /> Generate &amp; save barcodes</button>
        </div>
      </div>
      <div class="card space-y-3 p-4">
        <h2 class="font-semibold">Label settings</h2>
        <div><label class="label">Label size</label><select v-model="settings.size" class="input"><option v-for="(v, k) in SIZES" :key="k" :value="k">{{ v.label }}</option></select></div>
        <div><label class="label">Design</label>
          <select v-model="settings.style" class="input">
            <option value="retail">Retail · barcode on top, price on the right</option>
            <option value="classic">Classic · everything centred</option>
          </select>
        </div>
        <div class="grid grid-cols-2 gap-2 text-sm">
          <label class="flex items-center gap-2"><input v-model="settings.showName" type="checkbox" /> Item name</label>
          <label class="flex items-center gap-2"><input v-model="settings.showPrice" type="checkbox" /> Price</label>
          <label class="flex items-center gap-2"><input v-model="settings.showShop" type="checkbox" /> Shop name</label>
          <label class="flex items-center gap-2"><input v-model="settings.showCode" type="checkbox" /> Item code</label>
          <label v-if="settings.style === 'retail'" class="flex items-center gap-2"><input v-model="settings.showAttrs" type="checkbox" /> Size / colour</label>
        </div>
        <button class="btn-primary h-11 w-full" :disabled="!labels.length" @click="print"><Printer class="h-4 w-4" /> Print {{ labels.length }} label(s)</button>
        <p class="text-xs text-slate-500">In the print dialog choose your label printer, set margins to "None" and scale to 100%.</p>
      </div>
    </div>

    <div class="label-preview card min-h-[20rem] overflow-auto bg-slate-100 p-4" :class="!size.sheet && 'label-roll'">
      <div v-if="labels.length" class="mb-3 flex items-center justify-between text-xs text-slate-500 print:hidden">
        <span>Preview · {{ labels.length }} label{{ labels.length === 1 ? '' : 's' }} · {{ size.label }}</span>
        <span v-if="!size.sheet">Shown at 2× size · prints at real size</span>
      </div>
      <p v-if="!labels.length" class="p-10 text-center text-sm text-slate-400">Label preview appears here</p>
      <div id="labels-print" class="force-light">
        <div v-for="(pg, pi) in pages" :key="pi" class="label-sheet mb-4 bg-white shadow-sm" :style="[sheetStyle, { breakAfter: pi < pages.length - 1 ? 'page' : 'auto' }]">
          <template v-for="l in pg" :key="l.key">
            <!-- RETAIL: barcode on top, name + size / colour left, price right -->
            <div v-if="settings.style === 'retail'" class="lbl-retail"
              :class="{ 'lbl-has-attrs': settings.showAttrs && (l.attributes || []).length, 'lbl-with-shop': settings.showShop, 'lbl-small': size.h <= 30, 'lbl-tiny': size.h <= 26 }"
              :style="{ width: size.w + 'mm', height: size.h + 'mm', '--k': scale }">
              <div v-if="settings.showShop" class="lbl-shop">{{ s.profile.company_name }}</div>
              <svg :data-bars="l.barcode" class="lbl-bars" />
              <div class="lbl-digits">{{ l.barcode }}</div>
              <div class="lbl-bottom">
                <div class="lbl-info">
                  <div v-if="settings.showName" class="lbl-title">{{ l.title || l.item_name }}</div>
                  <div v-if="settings.showAttrs && (l.attributes || []).length" class="lbl-attrs">
                    <div v-for="a in l.attributes.slice(0, 3)" :key="a.attribute" class="lbl-attr">{{ a.attribute }}: {{ a.value }}</div>
                  </div>
                  <div v-if="settings.showCode" class="lbl-attr">{{ l.item_code }}</div>
                </div>
                <div v-if="settings.showPrice" class="lbl-price">
                  <span class="lbl-cur">{{ currency }}</span><span class="lbl-amt" :class="amount(l.rate).length > 6 ? 'lbl-amt-long' : ''">{{ amount(l.rate) }}</span>
                </div>
              </div>
            </div>
            <!-- CLASSIC: centred -->
            <div v-else class="flex flex-col items-center justify-center overflow-hidden px-[1.5mm] text-center leading-tight text-black outline outline-1 outline-dashed outline-slate-200"
              :style="{ width: size.w + 'mm', height: size.h + 'mm' }">
              <div v-if="settings.showShop" class="w-full truncate text-[7pt] font-semibold">{{ s.profile.company_name }}</div>
              <div v-if="settings.showName" class="line-clamp-2 w-full text-[7.5pt] font-medium">{{ l.item_name }}</div>
              <svg :data-code="l.barcode" class="max-h-[60%] max-w-full" />
              <div class="flex w-full items-baseline justify-between gap-1">
                <span v-if="settings.showCode" class="truncate text-[6.5pt]">{{ l.item_code }}</span>
                <span v-if="settings.showPrice" class="ml-auto text-[9pt] font-bold">{{ money(l.rate) }}</span>
              </div>
            </div>
          </template>
        </div>
      </div>
    </div>
  </div>
</template>

<style>
/* screen preview only: roll labels side by side and enlarged. Scoped under .label-preview,
   which is not part of what gets printed (utils/print.js copies #labels-print alone). */
.label-preview.label-roll #labels-print { display: flex; flex-wrap: wrap; gap: 10px; align-items: flex-start; justify-content: center; zoom: 2; }
.label-preview.label-roll #labels-print .label-sheet { width: fit-content; margin: 0; border-radius: 2px; box-shadow: 0 1px 4px rgb(15 23 42 / .14); }
</style>
