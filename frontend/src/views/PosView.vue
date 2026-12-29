<script setup>
import { ref, computed, watch, watchEffect, onMounted, onActivated, onDeactivated, onBeforeUnmount, nextTick } from 'vue'
import { posBar } from '@/stores/posBar'
import { api } from '@/api'
import { useSession } from '@/stores/session'
import { money, qty, debounce } from '@/utils/format'
import { toast, toastError } from '@/stores/toast'
import { ui, beepOk, beepError, enterCounterMode, exitCounterMode } from '@/stores/ui'
import { confirmDialog } from '@/stores/dialog'
import Modal from '@/components/Modal.vue'
import PartyPicker from '@/components/PartyPicker.vue'
import ReceiptView from '@/components/ReceiptView.vue'
import { printReceipt as printFromFrame } from '@/utils/print'
import ItemDetailsModal from '@/components/ItemDetailsModal.vue'
import ShiftGate from '@/components/ShiftGate.vue'
import ExchangeStartModal from '@/components/ExchangeStartModal.vue'
import ExchangeReceipt from '@/components/ExchangeReceipt.vue'
import ExpenseModal from '@/components/ExpenseModal.vue'
import VariantPicker from '@/components/VariantPicker.vue'
import CouponModal from '@/components/CouponModal.vue'
import ReturnFinderModal from '@/components/ReturnFinderModal.vue'
import ReturnModal from '@/components/ReturnModal.vue'
import { categoryIcon } from '@/utils/categoryIcon'
import { useRouter } from 'vue-router'
import {
  Minus, Plus, Trash2, PauseCircle, PlayCircle, Printer, Banknote, CreditCard, ShoppingCart, Heart, Star,
  Loader2, ScanLine, PackageOpen, Percent, Info, Image as ImageIcon, Clock, Layers, ArrowLeftRight, Wallet, X, Lock,
  Undo2, UserPlus, ChevronLeft, ChevronRight, MoreHorizontal, TicketPercent, LayoutGrid, Maximize2, ArrowRight, Crown, Barcode, Tag,
  Smartphone, Delete, CheckCircle2, User,
} from 'lucide-vue-next'

const s = useSession()
const router = useRouter()
const P = computed(() => s.profile)

// ---------------------------------------------------------------- items
const search = ref('')
const group = ref('')
const groups = ref([])
const items = ref([])
const loadingItems = ref(false)
const searchInput = ref(null)

async function loadItems() {
  loadingItems.value = true
  try {
    const fav = group.value === '__fav'
    items.value = await api.items({ profile: P.value.name, search: search.value, item_group: fav ? '' : group.value, favorites: fav ? 1 : 0, page_length: 80 })
  } catch (e) { toastError(e) } finally { loadingItems.value = false }
}
// ---------------------------------------------------------------- category row (no scrollbar)
const chipRow = ref(null)
const chipLeft = ref(false)
const chipRight = ref(false)
function chipEdges() {
  const el = chipRow.value
  if (!el) return
  chipLeft.value = el.scrollLeft > 4
  chipRight.value = el.scrollLeft + el.clientWidth < el.scrollWidth - 4
}
function chipWheel(e) {
  const el = chipRow.value
  if (!el || el.scrollWidth <= el.clientWidth || Math.abs(e.deltaX) > Math.abs(e.deltaY)) return
  e.preventDefault()
  el.scrollLeft += e.deltaY
}
function chipScroll(dir) {
  const el = chipRow.value
  if (el) el.scrollBy({ left: dir * el.clientWidth * 0.7, behavior: 'smooth' })
}
watch(groups, () => nextTick(chipEdges))
watch(group, () => nextTick(() => {
  chipRow.value?.querySelector('.chip-active')?.scrollIntoView({ block: 'nearest', inline: 'nearest', behavior: 'smooth' })
}))
onMounted(() => { window.addEventListener('resize', chipEdges); nextTick(chipEdges) })
onBeforeUnmount(() => window.removeEventListener('resize', chipEdges))
onActivated(() => nextTick(chipEdges))

const totalCount = computed(() => groups.value.reduce((a, g) => a + Number(g.count || 0), 0))

// ---------------------------------------------------------------- favorites
const favs = ref(new Set())
async function toggleFav(it) {
  try {
    favs.value = new Set(await api.toggleFavorite(it.item_code))
    if (group.value === '__fav') loadItems()
  } catch (e) { toastError(e) }
}

// ---------------------------------------------------------------- variants
const variantFor = ref(null)
function addVariant(v, times) {
  variantFor.value = null
  addItem(v, times)
}
const debouncedLoad = debounce(loadItems, 250)
watch(search, debouncedLoad)
watch(group, loadItems)

const searchShake = ref(false)
function notFound(msg) {
  beepError()
  toast(msg, 'error')
  searchInput.value?.select()
  searchShake.value = false
  nextTick(() => { searchShake.value = true; setTimeout(() => (searchShake.value = false), 400) })
}
async function onSearchEnter() {
  const raw = search.value.trim()
  if (!raw) return
  // "5*code" adds 5 at once
  const m = raw.match(/^(\d+(?:\.\d+)?)\s*\*\s*(.+)$/)
  const times = m ? Number(m[1]) : 1
  const code = m ? m[2].trim() : raw
  try {
    const it = await api.scan(P.value.name, code)
    if (it) { addItem(it, times); search.value = ''; return }
  } catch (e) { beepError(); toastError(e); return }
  if (items.value.length === 1) { addItem(items.value[0], times); search.value = '' }
  else if (!items.value.length) notFound(`No item found for "${code}"`)
}

// ---------------------------------------------------------------- cart
const cart = ref([]) // {item_code, item_name, uom, qty, rate, list_rate, discount_percentage, actual_qty, is_stock_item}
const customer = ref(null)
const extraDiscount = ref({ type: 'amount', value: 0 })
const totals = ref(null)
const previewing = ref(false)

let uidSeq = 0
function flash(row) {
  row.flash = false
  nextTick(() => { row.flash = true; setTimeout(() => (row.flash = false), 900) })
}
function addItem(it, times = 1) {
  // templates open the size / colour picker
  if (it.has_variants) { variantFor.value = it.item_code; return }
  // serial-number items need the numbers entered: open the details panel
  if (it.has_serial_no) { details.value = { itemCode: it.item_code, line: null }; return }
  beepOk()
  const row = cart.value.find((r) => r.item_code === it.item_code && r.uom === it.stock_uom && !r.rateEdited && !r.batch_no)
  if (row) { row.qty = Number(row.qty) + times; flash(row); return }
  cart.value.unshift({
    uid: ++uidSeq, flash: true,
    item_code: it.item_code, item_name: it.item_name, image: it.image, stock_uom: it.stock_uom,
    variant_label: it.variant_label || '',
    uom: it.stock_uom, conversion_factor: 1, qty: times,
    rate: Number(it.rate), list_rate: Number(it.rate), discount_percentage: 0,
    actual_qty: Number(it.actual_qty), is_stock_item: it.is_stock_item,
    has_batch_no: it.has_batch_no, has_serial_no: it.has_serial_no, batch_no: '', serial_no: '',
  })
  if (!Number(it.rate)) toast(`${it.item_name} has no selling price`, 'info')
}

// ---------------------------------------------------------------- item details panel
const details = ref(null) // { itemCode, line }
function openLine(r) { details.value = { itemCode: r.item_code, line: r } }
function applyLine(data) {
  Object.assign(details.value.line, data)
  details.value = null
}
function addFromDetails(data) {
  const row = cart.value.find((r) => r.item_code === data.item_code && r.uom === data.uom && (r.batch_no || '') === (data.batch_no || '') && !r.rateEdited && !data.rateEdited && !data.serial_no)
  if (row) { row.qty = Number(row.qty) + Number(data.qty); flash(row) }
  else cart.value.unshift({ ...data, uid: ++uidSeq, flash: true })
  beepOk()
  details.value = null
}
function removeLine() { remove(details.value.line); details.value = null }

// ---------------------------------------------------------------- picture toggle
const showImages = ref((() => {
  try {
    const v = localStorage.getItem('one_pos_images')
    if (v !== null) return v !== '0'
  } catch { /* ignore */ }
  return s.settings.show_images !== 0
})())
watch(showImages, (v) => { try { localStorage.setItem('one_pos_images', v ? '1' : '0') } catch { /* ignore */ } })
function inc(r, d) { r.qty = Math.max(0, Number(r.qty) + d); if (!r.qty) remove(r) }
function remove(r) { cart.value.splice(cart.value.indexOf(r), 1) }
function lineTotal(r) { return Number(r.qty) * Number(r.rate) * (1 - Number(r.discount_percentage || 0) / 100) }

const localSubtotal = computed(() => cart.value.reduce((a, r) => a + lineTotal(r), 0))
const itemCount = computed(() => cart.value.reduce((a, r) => a + Number(r.qty || 0), 0))
// the server preview belongs to one version of the cart; while a newer one is being
// priced, show the local sum instead of a total (and discount) for the old cart
const totalsStale = ref(false)
const saleTotal = computed(() => (totals.value && !totalsStale.value ? totals.value.payable : localSubtotal.value))

// ---------------------------------------------------------------- exchange
const exchange = ref(null) // {invoice, customer, return_items, lines, value, credit, owed}
const showExchange = ref(false)
const xResult = ref(null)
const showExpense = ref(false)
function startExchange(x) {
  if (cart.value.length) holdSale()
  exchange.value = x
  customer.value = x.customer
  showExchange.value = false
  nextTick(() => searchInput.value?.focus())
}
function cancelExchange() { exchange.value = null; customer.value = null }
// what the customer pays now (negative: money goes back to the customer)
const discountShown = computed(() => (totals.value && !totalsStale.value ? localSubtotal.value + totals.value.total_taxes - totals.value.grand_total : 0))
const payable = computed(() => saleTotal.value - (exchange.value ? Number(exchange.value.credit || 0) : 0))

function payload(extra = {}) {
  return {
    profile: P.value.name,
    customer: customer.value?.name,
    items: cart.value.map((r) => ({
      item_code: r.item_code, qty: r.qty, uom: r.uom,
      rate: r.rate !== r.list_rate ? r.rate : undefined,
      discount_percentage: r.discount_percentage,
      batch_no: r.batch_no || undefined, serial_no: r.serial_no || undefined,
    })),
    coupon_code: coupon.value?.code || undefined,
    discount_amount: extraDiscount.value.type === 'amount' ? Number(extraDiscount.value.value || 0) : 0,
    additional_discount_percentage: extraDiscount.value.type === 'percent' ? Number(extraDiscount.value.value || 0) : 0,
    ...extra,
  }
}

let previewSeq = 0
const refreshTotals = debounce(async () => {
  if (!cart.value.length) { totals.value = null; return }
  const seq = ++previewSeq
  previewing.value = true
  try {
    const t = await api.preview(payload())
    if (seq === previewSeq) { totals.value = t; totalsStale.value = false }
  } catch (e) {
    if (seq === previewSeq) {
      totals.value = null
      // a coupon that no longer fits the cart is dropped instead of blocking the sale
      if (coupon.value && /coupon/i.test(e.message || '')) { toast(`Coupon removed: ${e.message}`, 'info'); coupon.value = null } else toastError(e)
    }
  } finally { if (seq === previewSeq) previewing.value = false }
}, 350)

// ---------------------------------------------------------------- coupon / discount
const coupon = ref(null) // {code, description}
const showCoupon = ref(false)
const showDiscount = ref(false)
function applyCoupon(c) { coupon.value = c; showCoupon.value = false; toast(`Coupon ${c.code} applied: ${c.description}`) }
async function applyPromo() {
  if (!s.settings.promo_coupon) return
  try { applyCoupon(await api.checkCoupon({ profile: P.value.name, code: s.settings.promo_coupon, customer: customer.value?.name })) } catch (e) { toastError(e) }
}
watch([cart, customer, extraDiscount, coupon], () => { totalsStale.value = true; refreshTotals() }, { deep: true })

async function clearAll() {
  if (!cart.value.length) return
  if (cart.value.length > 1 && !(await confirmDialog({ title: 'Clear the cart?', message: `${cart.value.length} lines will be removed.`, confirmText: 'Clear all', danger: true }))) return
  clearSale()
}
function clearSale() {
  cart.value = []
  customer.value = null
  exchange.value = null
  coupon.value = null
  showDiscount.value = false
  extraDiscount.value = { type: 'amount', value: 0 }
  totals.value = null
}

// ---------------------------------------------------------------- hold / resume
const HELD_KEY = () => `one_pos_held_${P.value.name}`
const held = ref([])
const showHeld = ref(false)
function readHeld() { try { held.value = JSON.parse(localStorage.getItem(HELD_KEY()) || '[]') } catch { held.value = [] } }
function writeHeld() { try { localStorage.setItem(HELD_KEY(), JSON.stringify(held.value)) } catch { /* private mode */ } }
function holdSale() {
  if (!cart.value.length) return
  held.value.unshift({ id: Date.now(), at: new Date().toLocaleTimeString(), cart: cart.value, customer: customer.value, extraDiscount: extraDiscount.value, total: payable.value })
  writeHeld(); clearSale(); toast('Bill put on hold')
}
function resume(h) {
  if (cart.value.length) holdSale()
  cart.value = h.cart; customer.value = h.customer; extraDiscount.value = h.extraDiscount
  held.value = held.value.filter((x) => x.id !== h.id); writeHeld(); showHeld.value = false
}
function dropHeld(h) { held.value = held.value.filter((x) => x.id !== h.id); writeHeld() }

// ---------------------------------------------------------------- return / more / new customer
const showReturnFind = ref(false)
const returnInvoice = ref(null)
function pickReturn(name) { showReturnFind.value = false; returnInvoice.value = name }
function onReturned(r) { returnInvoice.value = null; toast(`Return ${r.name} saved`); loadItems() }
const moreOpen = ref(false)
function moreBlur() { setTimeout(() => (moreOpen.value = false), 150) }

// ---------------------------------------------------------------- payment
const showPay = ref(false)
const payments = ref({})
const submitting = ref(false)
const lastInvoice = ref(null)

const paidTotal = computed(() => Object.values(payments.value).reduce((a, v) => a + Number(v || 0), 0))
const change = computed(() => Math.max(0, paidTotal.value - payable.value))
const due = computed(() => Math.max(0, payable.value - paidTotal.value))
const cashMode = computed(() => (P.value.payments.find((p) => p.type === 'Cash') || P.value.payments.find((p) => p.default) || P.value.payments[0])?.mode_of_payment)
// "Exact" first, then the next round amounts a customer is likely to hand over (Pakistani notes)
const quickCash = computed(() => {
  const t = Math.ceil(payable.value)
  const set = new Set([t])
  for (const n of [50, 100, 500, 1000, 5000]) if (n > t / 20) { const r = Math.ceil(t / n) * n; if (r > t) set.add(r) }
  for (const n of [500, 1000, 5000]) if (n > t) set.add(n)
  return [...set].sort((a, b) => a - b).slice(0, 6)
})

async function openPay() {
  if (!cart.value.length) return
  if (!P.value.payments.length) return toast('No payment modes in this POS Profile', 'error')
  await refreshTotalsNow()
  if (!totals.value) return
  if (exchange.value && payable.value <= 0.005) {
    const ok = await confirmDialog({
      title: 'Complete the exchange?',
      message: payable.value < -0.005 ? `Give back ${money(-payable.value)} to the customer.` : 'Nothing to pay: the return covers the new items.',
      confirmText: 'Complete exchange',
    })
    if (!ok) return
    payments.value = {}
    return submit()
  }
  payments.value = Object.fromEntries(P.value.payments.map((p) => [p.mode_of_payment, 0]))
  payments.value[cashMode.value] = Number(payable.value.toFixed(2))
  activeMode.value = cashMode.value
  fresh.value = true
  showPay.value = true
}
async function refreshTotalsNow() {
  previewing.value = true
  try { totals.value = await api.preview(payload()); totalsStale.value = false } catch (e) { toastError(e); totals.value = null } finally { previewing.value = false }
}
function setOnly(mode, amount) {
  for (const k of Object.keys(payments.value)) payments.value[k] = 0
  payments.value[mode] = amount
}
// payment window: chosen method, keypad and quick cash
const activeMode = ref(null)
const payInput = ref(null)
const fresh = ref(true) // the next keypad digit replaces the amount
const modeIcon = (p) => (p.type === 'Cash' ? Banknote : /jazz|easy|wallet|mobile|sadapay|nayapay/i.test(p.mode_of_payment) ? Smartphone : CreditCard)
function pickMode(mode) {
  // tapping a method puts the rest of the bill on it (split payment), if nothing is on it yet
  if (!Number(payments.value[mode])) {
    const others = paidTotal.value - Number(payments.value[mode] || 0)
    payments.value[mode] = Math.max(0, Number((payable.value - others).toFixed(2)))
  }
  activeMode.value = mode
  fresh.value = true
  nextTick(() => payInput.value?.focus())
}
function quick(n) {
  setOnly(cashMode.value, n)
  activeMode.value = cashMode.value
  fresh.value = true
}
function key(k) {
  const m = activeMode.value
  if (!m) return
  let v = fresh.value ? '' : String(Number(payments.value[m] || 0) || '')
  fresh.value = false
  if (k === 'back') v = v.slice(0, -1)
  else if (k === 'clear') v = ''
  else v = (v + k).replace(/^0+(?=\d)/, '')
  payments.value[m] = v === '' ? 0 : Number(v)
}

async function submit() {
  if (due.value > 0.009 && !customer.value) return toast('For credit (udhaar) select a customer first', 'error')
  submitting.value = true
  try {
    // Change is given in cash: send only what is needed beyond the non-cash amounts
    const rows = Object.entries(payments.value).map(([mode_of_payment, amount]) => ({ mode_of_payment, amount: Number(amount || 0) }))
    if (exchange.value) {
      const x = await api.exchange(payload({ payments: rows, invoice: exchange.value.invoice, return_items: exchange.value.return_items }))
      xResult.value = x
      toast(`Exchange saved: ${x.return.name} + ${x.sale.name}`)
    } else {
      const inv = await api.submit(payload({ payments: rows }))
      lastInvoice.value = inv
      toast(`Invoice ${inv.name} saved`)
    }
    showPay.value = false
    clearSale()
    loadItems()
    if (s.settings.auto_print) printReceipt()
  } catch (e) { toastError(e); s.refreshShift() } finally { submitting.value = false }
}
function printReceipt() { nextTick(printFromFrame) }
function newSale() { lastInvoice.value = null; xResult.value = null; nextTick(() => searchInput.value?.focus()) }

// ---------------------------------------------------------------- keyboard
function onKey(e) {
  if (!s.canBill || details.value) return
  if (showPay.value || lastInvoice.value || xResult.value || showHeld.value || showExchange.value || showExpense.value || variantFor.value || showCoupon.value || showReturnFind.value || returnInvoice.value) {
    if (showPay.value && e.key === 'F9') { e.preventDefault(); submit() }
    return
  }
  if (e.key === 'F2') { e.preventDefault(); searchInput.value?.focus() }
  if (e.key === 'F10') { e.preventDefault(); ui.counterMode ? exitCounterMode() : enterCounterMode() }
  if (e.key === 'Escape' && ui.counterMode) { exitCounterMode() }
  if (e.key === 'F9') { e.preventDefault(); openPay() }
  if (e.key === 'F8' || e.key === 'F6') { e.preventDefault(); holdSale() }
  if (e.key === 'F7') { e.preventDefault(); showHeld.value = true }
}
onMounted(async () => {
  readHeld()
  s.refreshShift()
  try { groups.value = await api.itemGroups(P.value.name) } catch (e) { toastError(e) }
  try { favs.value = new Set(await api.favorites()) } catch { /* ignore */ }
  loadItems()
  searchInput.value?.focus()
})
onActivated(() => { window.addEventListener('keydown', onKey); readHeld(); s.refreshShift() })
watch(() => s.canBill, (v) => { if (v) nextTick(() => searchInput.value?.focus()) })
const shiftSince = computed(() => (s.shift?.period_start_date || '').slice(11, 16))

// ---------------------------------------------------------------- header actions (Park, Resume, ...)
const onScreen = ref(false)
onMounted(() => (onScreen.value = true))
onActivated(() => (onScreen.value = true))
onDeactivated(() => (onScreen.value = false))
onBeforeUnmount(() => { onScreen.value = false; posBar.visible = false })
posBar.actions = {
  park: () => holdSale(),
  resume: () => (showHeld.value = true),
  exchange: () => (showExchange.value = true),
  ret: () => (showReturnFind.value = true),
  expense: () => (showExpense.value = true),
  pictures: () => (showImages.value = !showImages.value),
}
watchEffect(() => {
  Object.assign(posBar, {
    visible: onScreen.value && !!s.shift && s.canBill,
    held: held.value.length,
    canPark: cart.value.length > 0,
    exchange: !!exchange.value,
    showImages: showImages.value,
    shiftInfo: s.shift ? `Shift since ${shiftSince.value} · ${s.shift.name}` : '',
  })
})
onDeactivated(() => window.removeEventListener('keydown', onKey))
</script>

<template>
  <ShiftGate v-if="s.shift && !s.canBill" />
  <div v-else-if="!s.shift" class="flex h-full items-center justify-center text-slate-400"><Loader2 class="h-5 w-5 animate-spin" /></div>
  <div v-else class="flex h-full flex-col gap-3 p-3 lg:flex-row">
    <!-- LEFT: items -->
    <section class="flex min-h-[60vh] min-w-0 flex-1 flex-col lg:min-h-0">
      <!-- toolbar -->
      <div class="mb-3 flex gap-2">
        <div class="relative flex-1">
          <ScanLine class="pointer-events-none absolute left-3.5 top-3.5 h-5 w-5 text-slate-400" />
          <input ref="searchInput" v-model="search" class="input h-12 rounded-xl pl-11 text-base shadow-sm" :class="{ shake: searchShake }"
            placeholder="Scan barcode or search items…  (F2)" @keydown.enter.prevent="onSearchEnter" />
          <kbd class="pointer-events-none absolute right-3 top-3.5 hidden rounded border border-slate-200 bg-slate-50 px-1.5 text-[11px] text-slate-400 sm:block">5*code = 5 pcs</kbd>
        </div>
        <button class="btn-secondary h-12 rounded-xl" :title="showImages ? 'Hide pictures' : 'Show pictures'" :class="showImages ? '' : 'opacity-60'" @click="showImages = !showImages">
          <ImageIcon class="h-4 w-4" />
        </button>
      </div>

      <!-- categories -->
      <div class="relative mb-3">
      <div ref="chipRow" class="no-scrollbar flex gap-1.5 overflow-x-auto py-0.5" @wheel="chipWheel" @scroll="chipEdges">
        <button class="chip" :class="{ 'chip-active': group === '' }" @click="group = ''">All <span class="chip-count">{{ totalCount }}</span></button>
        <button class="chip" :class="{ 'chip-active': group === '__fav' }" @click="group = '__fav'">
          <Heart class="h-3.5 w-3.5" :fill="group === '__fav' ? 'currentColor' : 'none'" /> Favorites <span class="chip-count">{{ favs.size }}</span>
        </button>
        <button v-for="g in groups" :key="g.name" class="chip" :class="{ 'chip-active': group === g.name }" @click="group = g.name">
          {{ g.name }} <span class="chip-count">{{ g.count }}</span>
        </button>
      </div>
      <div v-if="chipLeft" class="chip-fade left-0 bg-gradient-to-r">
        <button class="chip-arrow" title="Scroll left" @click="chipScroll(-1)"><ChevronLeft class="h-4 w-4" /></button>
      </div>
      <div v-if="chipRight" class="chip-fade right-0 justify-end bg-gradient-to-l">
        <button class="chip-arrow" title="More categories" @click="chipScroll(1)"><ChevronRight class="h-4 w-4" /></button>
      </div>
      </div>

      <!-- items -->
      <div class="relative min-h-0 flex-1 overflow-y-auto pr-0.5">
        <div v-if="loadingItems && !items.length" class="flex h-40 items-center justify-center text-slate-400"><Loader2 class="h-5 w-5 animate-spin" /></div>
        <div v-else-if="!items.length" class="flex h-40 flex-col items-center justify-center text-slate-400">
          <component :is="group === '__fav' ? Heart : PackageOpen" class="mb-2 h-8 w-8" />
          {{ group === '__fav' ? 'No favorites yet · tap the heart on an item' : 'No items found' }}
        </div>
        <div class="grid gap-3" :class="showImages
          ? (ui.counterMode ? 'grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5 2xl:grid-cols-6' : 'grid-cols-2 sm:grid-cols-3 xl:grid-cols-4 2xl:grid-cols-5')
          : 'grid-cols-2 sm:grid-cols-3 xl:grid-cols-4 2xl:grid-cols-6'">
          <div v-for="it in items" :key="it.item_code" class="item-card group" :class="{ 'opacity-60': it.stock_status === 'out' }" @click="addItem(it)">
            <div v-if="showImages" class="relative m-1.5 mb-0 aspect-[5/4] overflow-hidden rounded-lg" :class="it.image ? 'force-light bg-white' : 'bg-slate-50'">
              <img v-if="it.image" :src="it.image" class="absolute inset-0 h-full w-full object-contain p-2 transition duration-200 group-hover:scale-105" alt="" loading="lazy" />
              <span v-else class="absolute inset-0 flex items-center justify-center text-2xl font-semibold tracking-wide text-slate-300">{{ it.item_name.slice(0, 2).toUpperCase() }}</span>
              <span v-if="it.has_variants" class="absolute bottom-1.5 left-1.5 rounded-md bg-white/90 px-1.5 py-0.5 text-[10px] font-medium text-slate-600 shadow-sm ring-1 ring-slate-200">{{ it.variant_count }} options</span>
            </div>
            <div class="absolute right-2.5 top-2.5 flex flex-col gap-1">
              <button class="icon-chip" :class="favs.has(it.item_code) ? 'text-rose-500' : 'text-slate-400 opacity-0 group-hover:opacity-100 hover:text-rose-500'" title="Favorite" @click.stop="toggleFav(it)">
                <Heart class="h-3.5 w-3.5" :fill="favs.has(it.item_code) ? 'currentColor' : 'none'" />
              </button>
              <button v-if="!it.has_variants" class="icon-chip text-slate-400 opacity-0 group-hover:opacity-100 hover:text-brand-700" title="Item details"
                @click.stop="details = { itemCode: it.item_code, line: null }">
                <Info class="h-3.5 w-3.5" />
              </button>
            </div>
            <div class="flex flex-1 flex-col px-3 pb-2.5 pt-2">
              <div class="line-clamp-2 min-h-[2.4em] pr-5 text-[13px] font-medium leading-tight text-slate-800" :class="showImages ? '' : 'pr-7'">{{ it.item_name }}</div>
              <div class="mt-1 flex items-center gap-1.5 truncate text-[11px] text-slate-500">
                <span v-if="it.stock_status !== 'service'" class="h-2 w-2 shrink-0 rounded-full" :class="{ 'bg-emerald-500': it.stock_status === 'in', 'bg-amber-400': it.stock_status === 'low', 'bg-rose-500': it.stock_status === 'out' }"
                  :title="{ in: 'In stock', low: 'Low stock', out: 'Out of stock' }[it.stock_status]" />
                <span class="truncate">
                  <template v-if="it.stock_status === 'out'">Out of stock</template>
                  <template v-else-if="it.is_stock_item">{{ qty(it.actual_qty) }} {{ it.has_variants ? 'in stock' : it.stock_uom }}</template>
                  <template v-else>{{ it.item_group }}</template>
                  <template v-if="it.variant_label"> · {{ it.variant_label }}</template>
                </span>
              </div>
              <div class="mt-auto flex items-center justify-between gap-1 pt-2">
                <span class="tabular text-[15px] font-bold text-slate-900"><span v-if="it.has_variants && it.rate_max > it.rate" class="mr-0.5 text-[11px] font-normal text-slate-400">from</span>{{ money(it.rate) }}</span>
                <span class="add-btn"><Plus class="h-4 w-4" /></span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- promo banner -->
      <div v-if="s.settings.promo_enabled && s.settings.promo_title && !ui.counterMode"
        class="on-brand mt-3 flex items-center gap-4 overflow-hidden rounded-2xl bg-gradient-to-r from-brand-700 via-brand-600 to-brand-400 px-5 py-3 text-white shadow-sm">
        <div class="min-w-0 flex-1">
          <div class="truncate text-lg font-bold">{{ s.settings.promo_title }}</div>
          <div v-if="s.settings.promo_subtitle" class="truncate text-sm text-white/80">{{ s.settings.promo_subtitle }}</div>
        </div>
        <button v-if="s.settings.promo_coupon" class="shrink-0 rounded-xl bg-white/15 px-3 py-2 text-sm font-semibold ring-1 ring-white/40 hover:bg-white/25" @click="applyPromo">
          <Tag class="mr-1 inline h-4 w-4" /> Use {{ s.settings.promo_coupon }}
        </button>
        <img v-if="s.settings.promo_image" :src="s.settings.promo_image" class="hidden h-16 w-24 shrink-0 rounded-lg object-cover md:block" alt="" />
      </div>

    </section>

    <!-- RIGHT: cart -->
    <section class="card flex min-h-[28rem] w-full shrink-0 flex-col overflow-hidden lg:w-[24rem] xl:w-[27rem]">
      <div class="flex items-center justify-between border-b border-slate-100 px-4 py-3">
        <div class="flex items-center gap-2 text-base font-semibold"><ShoppingCart class="h-5 w-5 text-brand-600" /> Cart <span class="text-slate-400">({{ qty(itemCount) }})</span></div>
        <button class="text-sm font-medium text-rose-600 hover:underline disabled:opacity-40 disabled:no-underline" :disabled="!cart.length" @click="clearAll">Clear All</button>
      </div>
      <div v-if="exchange" class="border-b border-violet-200 bg-violet-50 p-3">
        <div class="flex items-start justify-between gap-2">
          <div class="min-w-0">
            <div class="flex items-center gap-1.5 text-sm font-semibold text-violet-900"><ArrowLeftRight class="h-4 w-4" /> Exchange · {{ exchange.invoice }}</div>
            <div class="mt-0.5 flex items-center gap-1 text-xs text-violet-700"><Lock class="h-3 w-3" /> {{ exchange.customer.label }}</div>
          </div>
          <button class="rounded p-1 text-violet-700 hover:bg-violet-100" title="Cancel exchange" @click="cancelExchange"><X class="h-4 w-4" /></button>
        </div>
        <div class="mt-2 space-y-0.5 text-xs text-violet-800">
          <div v-for="(l, i) in exchange.lines" :key="i" class="flex justify-between"><span class="truncate">↩ {{ l.item_name }} × {{ qty(l.qty) }}</span><span>−{{ money(l.qty * l.rate) }}</span></div>
        </div>
      </div>
      <div v-else class="border-b border-slate-100 px-3 py-2.5">
        <PartyPicker v-model="customer" type="customer" :placeholder="P.customer ? `${P.customer} · search or add customer` : (s.settings.require_customer ? 'Customer required · search or add' : 'Walk-in customer · search or add')" />
      </div>

      <div class="min-h-0 flex-1 overflow-y-auto">
        <div v-if="!cart.length" class="flex h-full flex-col items-center justify-center p-8 text-center text-sm text-slate-400">
          <span class="mb-3 rounded-full bg-slate-100 p-4"><ShoppingCart class="h-8 w-8" /></span>
          {{ exchange ? 'Scan or tap the new items the customer takes' : 'Cart is empty · scan or tap items to start' }}
        </div>
        <div v-for="r in cart" :key="r.uid || r.item_code + r.uom" class="flex gap-3 border-b border-slate-100 px-3 py-2.5" :class="{ 'line-flash': r.flash }">
          <button class="h-14 w-14 shrink-0 overflow-hidden rounded-lg ring-1 ring-slate-200" :class="r.image ? 'force-light bg-white' : 'bg-brand-50'" @click="openLine(r)">
            <img v-if="r.image" :src="r.image" class="h-full w-full object-contain p-0.5" alt="" />
            <span v-else class="flex h-full items-center justify-center text-sm font-semibold text-brand-400">{{ r.item_name.slice(0, 2).toUpperCase() }}</span>
          </button>
          <div class="min-w-0 flex-1">
            <button class="flex w-full items-start justify-between gap-2 text-left" title="Edit line / item details" @click="openLine(r)">
              <div class="min-w-0">
                <div class="truncate text-sm font-semibold">{{ r.item_name }}</div>
                <div class="truncate text-xs text-slate-500">
                  <span v-if="r.variant_label">{{ r.variant_label }} · </span>{{ money(r.rate) }}<span v-if="r.uom !== r.stock_uom"> / {{ r.uom }}</span>
                  <span v-if="r.discount_percentage" class="text-emerald-600"> −{{ r.discount_percentage }}%</span>
                  <span v-if="r.batch_no" class="ml-1 inline-flex items-center gap-0.5 text-violet-600"><Layers class="h-3 w-3" />{{ r.batch_no }}</span>
                </div>
                <div v-if="r.is_stock_item && r.qty * (r.conversion_factor || 1) > r.actual_qty" class="text-xs text-rose-600">only {{ qty(r.actual_qty) }} {{ r.stock_uom }} in stock</div>
              </div>
              <div class="tabular text-right text-sm font-bold">{{ money(lineTotal(r)) }}</div>
            </button>
            <div class="mt-1.5 flex items-center gap-2">
              <div class="flex items-center rounded-lg ring-1 ring-slate-300">
                <button class="px-2 py-1 hover:bg-slate-100" @click="inc(r, -1)"><Minus class="h-3.5 w-3.5" /></button>
                <input v-model.number="r.qty" type="number" min="0" step="any" class="w-12 border-x border-slate-300 bg-transparent py-0.5 text-center text-sm outline-none" />
                <button class="px-2 py-1 hover:bg-slate-100" @click="inc(r, 1)"><Plus class="h-3.5 w-3.5" /></button>
              </div>
              <input v-if="P.allow_rate_change" v-model.number="r.rate" type="number" step="any" min="0" class="input w-20 py-0.5" title="Rate" @input="r.rateEdited = 1" />
              <div v-if="P.allow_discount_change" class="relative">
                <input v-model.number="r.discount_percentage" type="number" min="0" max="100" step="any" class="input w-16 py-0.5 pr-5" title="Discount %" />
                <Percent class="absolute right-1.5 top-1.5 h-3 w-3 text-slate-400" />
              </div>
              <button class="ml-auto rounded p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600" @click="remove(r)"><Trash2 class="h-4 w-4" /></button>
            </div>
          </div>
        </div>
      </div>

      <div class="cart-foot">
        <!-- coupon + bill discount -->
        <div class="grid gap-2" :class="P.allow_discount_change ? 'grid-cols-2' : 'grid-cols-1'">
          <div v-if="coupon" class="flex min-w-0 items-center gap-1.5 rounded-lg bg-emerald-50 px-2.5 py-2 ring-1 ring-emerald-200 dark:bg-emerald-500/10 dark:ring-emerald-500/30" :title="coupon.description">
            <TicketPercent class="h-4 w-4 shrink-0 text-emerald-600" />
            <span class="min-w-0 flex-1 truncate text-xs font-semibold text-emerald-800 dark:text-emerald-300">{{ coupon.code }}</span>
            <button class="rounded p-0.5 text-emerald-700 hover:bg-emerald-100 dark:text-emerald-300" title="Remove coupon" @click="coupon = null"><X class="h-3.5 w-3.5" /></button>
          </div>
          <button v-else class="foot-btn" :disabled="!!exchange" @click="showCoupon = true"><TicketPercent class="h-4 w-4" /> Add coupon</button>

          <template v-if="P.allow_discount_change">
            <div v-if="showDiscount || extraDiscount.value" class="flex items-center rounded-lg bg-white ring-1 ring-brand-300 focus-within:ring-2 focus-within:ring-brand-500">
              <button class="h-full rounded-l-lg px-2 text-xs font-semibold text-brand-700 hover:bg-brand-50" title="Switch Rs / %"
                @click="extraDiscount.type = extraDiscount.type === 'amount' ? 'percent' : 'amount'">{{ extraDiscount.type === 'amount' ? 'Rs' : '%' }}</button>
              <input v-model.number="extraDiscount.value" type="number" min="0" step="any" class="w-full min-w-0 bg-transparent py-2 text-right text-sm outline-none" placeholder="Discount" />
              <button class="px-1.5 text-slate-400 hover:text-rose-600" title="Remove discount" @click="extraDiscount.value = 0; showDiscount = false"><X class="h-3.5 w-3.5" /></button>
            </div>
            <button v-else class="foot-btn" @click="showDiscount = true"><Percent class="h-4 w-4" /> Discount</button>
          </template>
        </div>

        <!-- bill summary -->
        <div class="bill-card">
          <div class="flex items-center justify-between text-slate-500">
            <span class="flex items-center gap-1.5">Subtotal <span class="rounded-full bg-slate-100 px-1.5 text-[11px] font-semibold text-slate-600">{{ qty(itemCount) }} items</span></span>
            <span class="tabular text-slate-700">{{ money(localSubtotal) }}</span>
          </div>
          <div v-if="discountShown > 0.005" class="flex justify-between text-emerald-600"><span>Discount<span v-if="coupon"> · {{ coupon.code }}<template v-if="extraDiscount.value"> + bill</template></span></span><span class="tabular">−{{ money(discountShown) }}</span></div>
          <template v-if="totals">
            <div v-for="t in totals.taxes" :key="t.description" class="flex justify-between text-slate-500"><span>{{ t.description }}</span><span class="tabular text-slate-700">{{ money(t.amount) }}</span></div>
          </template>
          <div v-if="totals?.rounding_adjustment" class="flex justify-between text-slate-400"><span>Rounding</span><span class="tabular">{{ money(totals.rounding_adjustment) }}</span></div>
          <template v-if="exchange">
            <div class="flex justify-between text-slate-500"><span>New items total</span><span class="tabular text-slate-700">{{ money(saleTotal) }}</span></div>
            <div class="flex justify-between text-violet-600"><span>Return credit</span><span class="tabular">−{{ money(exchange.credit) }}</span></div>
          </template>
          <div class="mt-1 flex items-end justify-between border-t border-dashed border-slate-200 pt-2.5" :class="payable < -0.005 ? 'text-violet-700' : 'text-slate-900'">
            <div>
              <div class="text-[13px] font-semibold">{{ exchange ? (payable < -0.005 ? 'Give back' : 'Customer pays') : 'Total' }}</div>
              <div v-if="discountShown > 0.005 && !exchange" class="mt-0.5 inline-flex rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-700">You save {{ money(discountShown) }}</div>
            </div>
            <span class="tabular flex items-center gap-2 text-[28px] font-extrabold leading-none tracking-tight"><Loader2 v-if="previewing" class="h-4 w-4 animate-spin text-slate-400" />{{ money(Math.abs(payable)) }}</span>
          </div>
        </div>

        <button class="pay-btn" :disabled="!cart.length || previewing" @click="openPay">
          <template v-if="exchange && payable <= 0.005"><span class="flex items-center gap-2.5"><span class="pay-ic"><ArrowLeftRight class="h-5 w-5" /></span>Complete exchange</span><ArrowRight class="h-5 w-5" /></template>
          <template v-else>
            <span class="flex items-center gap-2.5"><span class="pay-ic"><Banknote class="h-5 w-5" /></span>Pay<kbd class="rounded-md bg-white/20 px-1.5 py-0.5 text-[11px] font-semibold">F9</kbd></span>
            <span class="tabular flex items-center gap-1.5 text-xl font-extrabold">{{ money(Math.max(payable, 0)) }}<ArrowRight class="h-5 w-5" /></span>
          </template>
        </button>
      </div>
    </section>

    <ItemDetailsModal v-if="details" :item-code="details.itemCode" :line="details.line"
      @close="details = null" @apply="applyLine" @add="addFromDetails" @remove="removeLine" />
    <VariantPicker v-if="variantFor" :template="variantFor" @close="variantFor = null" @add="addVariant" />
    <CouponModal v-if="showCoupon" :customer="customer?.name" @close="showCoupon = false" @apply="applyCoupon" />
    <ReturnFinderModal v-if="showReturnFind" @close="showReturnFind = false" @pick="pickReturn" />
    <ReturnModal v-if="returnInvoice" :invoice="returnInvoice" @close="returnInvoice = null" @done="onReturned" />
    <!-- Payment -->
    <Modal v-if="showPay" :title="exchange ? 'Exchange · payment of the difference' : 'Payment'" size="lg" @close="showPay = false">
      <div class="grid gap-5 md:grid-cols-[minmax(0,1fr)_15.5rem]">
        <div class="min-w-0 space-y-4">
          <div class="pay-hero">
            <div class="text-xs font-medium uppercase tracking-wider text-white/70">Amount to pay</div>
            <div class="tabular mt-1 text-[34px] font-extrabold leading-none tracking-tight">{{ money(payable) }}</div>
            <div class="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-white/80">
              <span class="flex items-center gap-1"><ShoppingCart class="h-3.5 w-3.5" />{{ qty(itemCount) }} items</span>
              <span class="flex items-center gap-1"><User class="h-3.5 w-3.5" />{{ customer?.label || 'Walk-in customer' }}</span>
            </div>
          </div>

          <div>
            <div class="label">Payment method <span class="font-normal normal-case text-slate-400">· tap to pay the rest with it, or split between methods</span></div>
            <div class="grid gap-2" :class="P.payments.length > 2 ? 'grid-cols-3' : 'grid-cols-2'">
              <button v-for="p in P.payments" :key="p.mode_of_payment" type="button" class="mode-tile" :class="activeMode === p.mode_of_payment && 'mode-on'" @click="pickMode(p.mode_of_payment)">
                <span class="flex items-center gap-2 text-sm font-semibold"><component :is="modeIcon(p)" class="h-4 w-4" />{{ p.mode_of_payment }}</span>
                <span class="tabular text-left text-[13px]" :class="Number(payments[p.mode_of_payment]) ? 'font-semibold text-slate-900' : 'text-slate-400'">{{ Number(payments[p.mode_of_payment]) ? money(payments[p.mode_of_payment]) : 'Not used' }}</span>
                <CheckCircle2 v-if="activeMode === p.mode_of_payment" class="absolute right-2 top-2 h-4 w-4 text-brand-600" />
              </button>
            </div>
          </div>

          <div v-if="activeMode">
            <label class="label" for="pay-amount">{{ activeMode }} received</label>
            <input id="pay-amount" ref="payInput" v-model.number="payments[activeMode]" type="number" min="0" step="any" inputmode="decimal"
              class="input h-12 text-right text-xl font-bold" @focus="$event.target.select()" @input="fresh = false" />
          </div>

          <div class="grid grid-cols-3 gap-2 text-center">
            <div class="rounded-xl bg-slate-50 p-2.5 ring-1 ring-slate-200/70"><div class="text-[11px] font-medium text-slate-500">Received</div><div class="tabular text-base font-bold text-slate-900">{{ money(paidTotal) }}</div></div>
            <div class="rounded-xl p-2.5 ring-1" :class="change > 0 ? 'bg-emerald-50 ring-emerald-200' : 'bg-slate-50 ring-slate-200/70'"><div class="text-[11px] font-medium" :class="change > 0 ? 'text-emerald-700' : 'text-slate-500'">Change to give</div><div class="tabular text-base font-bold" :class="change > 0 ? 'text-emerald-700' : 'text-slate-400'">{{ money(change) }}</div></div>
            <div class="rounded-xl p-2.5 ring-1" :class="due > 0 ? 'bg-amber-50 ring-amber-200' : 'bg-slate-50 ring-slate-200/70'"><div class="text-[11px] font-medium" :class="due > 0 ? 'text-amber-700' : 'text-slate-500'">Credit (udhaar)</div><div class="tabular text-base font-bold" :class="due > 0 ? 'text-amber-700' : 'text-slate-400'">{{ money(due) }}</div></div>
          </div>
          <p v-if="due > 0" class="text-xs text-amber-700">{{ customer ? `The balance will be recorded as credit against ${customer.label}.` : 'Select a customer first to sell on credit (udhaar).' }}</p>
        </div>

        <!-- quick cash + keypad (touch screens) -->
        <div class="space-y-3">
          <div v-if="cashMode">
            <div class="label">Quick cash</div>
            <div class="grid grid-cols-3 gap-1.5">
              <button v-for="(n, i) in quickCash" :key="n" type="button" class="quick-cash" :class="i === 0 && 'quick-exact'" @click="quick(n)">{{ i === 0 ? 'Exact' : money(n, false) }}</button>
            </div>
          </div>
          <div>
            <div class="label">Keypad</div>
            <div class="grid grid-cols-3 gap-1.5">
              <button v-for="k in ['1', '2', '3', '4', '5', '6', '7', '8', '9', '00', '0', 'back']" :key="k" type="button" class="key" @click="key(k)">
                <Delete v-if="k === 'back'" class="h-5 w-5" /><template v-else>{{ k }}</template>
              </button>
            </div>
            <button type="button" class="btn-ghost mt-1.5 w-full text-xs" @click="key('clear')">Clear amount</button>
          </div>
        </div>
      </div>
      <template #footer>
        <button class="btn-secondary" @click="showPay = false">Back</button>
        <button class="btn-pay h-11 min-w-48 px-5 text-[15px]" :disabled="submitting || (due > 0.009 && !customer)" @click="submit">
          <Loader2 v-if="submitting" class="h-4 w-4 animate-spin" /><CheckCircle2 v-else class="h-4 w-4" />
          {{ exchange ? 'Complete exchange' : change > 0 ? `Complete · change ${money(change)}` : 'Complete sale' }}
          <kbd class="rounded bg-white/20 px-1.5 text-[11px]">F9</kbd>
        </button>
      </template>
    </Modal>

    <!-- Receipt -->
    <Modal v-if="lastInvoice" :title="`Sale complete · ${lastInvoice.name}`" size="sm" @close="newSale">
      <div class="max-h-[60vh] overflow-y-auto rounded-lg bg-slate-100 p-2"><ReceiptView :inv="lastInvoice" /></div>
      <template #footer>
        <button class="btn-secondary" @click="printReceipt"><Printer class="h-4 w-4" /> Print</button>
        <button class="btn-primary" autofocus @click="newSale">New sale</button>
      </template>
    </Modal>

    <Modal v-if="xResult" title="Exchange complete" size="sm" @close="newSale">
      <div class="max-h-[60vh] overflow-y-auto rounded-lg bg-slate-100 p-2"><ExchangeReceipt :x="xResult" /></div>
      <template #footer>
        <button class="btn-secondary" @click="printReceipt"><Printer class="h-4 w-4" /> Print</button>
        <button class="btn-primary" autofocus @click="newSale">New sale</button>
      </template>
    </Modal>

    <ExchangeStartModal v-if="showExchange" @close="showExchange = false" @start="startExchange" />
    <ExpenseModal v-if="showExpense" @close="showExpense = false" @saved="showExpense = false" />

    <!-- Held bills -->
    <Modal v-if="showHeld" title="Held bills" size="md" @close="showHeld = false">
      <p v-if="!held.length" class="text-sm text-slate-500">No bills on hold.</p>
      <div v-for="h in held" :key="h.id" class="mb-2 flex items-center justify-between rounded-lg border border-slate-200 p-3">
        <div>
          <div class="font-medium">{{ h.customer?.label || 'Walk-in' }} · {{ money(h.total) }}</div>
          <div class="text-xs text-slate-500">{{ h.cart.length }} lines · held at {{ h.at }}</div>
        </div>
        <div class="flex gap-2">
          <button class="btn-ghost p-2 text-rose-600" @click="dropHeld(h)"><Trash2 class="h-4 w-4" /></button>
          <button class="btn-primary py-1.5" @click="resume(h)">Resume</button>
        </div>
      </div>
    </Modal>
  </div>
</template>
