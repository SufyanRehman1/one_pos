<script setup>
// Shown on the billing screen when the user can't bill yet: open a shift
// (ERPNext POS Opening Entry), or explain why the counter is blocked.
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '@/api'
import { useSession } from '@/stores/session'
import { money, fmtDate } from '@/utils/format'
import { toast, toastError } from '@/stores/toast'
import { Lock, AlertTriangle, Loader2, Wallet, Store, Calculator, History, Sun, Moon, Sunrise, ArrowRight } from 'lucide-vue-next'

const s = useSession()
const router = useRouter()
const sh = computed(() => s.shift || {})
const busy = ref(false)
const amounts = ref(Object.fromEntries(s.profile.payments.map((p) => [p.mode_of_payment, 0])))
const cashMode = computed(() => (s.profile.payments.find((p) => p.type === 'Cash') || s.profile.payments[0])?.mode_of_payment)

// live clock
const now = ref(new Date())
let timer
onMounted(() => { timer = setInterval(() => (now.value = new Date()), 1000 * 15) })
onBeforeUnmount(() => clearInterval(timer))
const greeting = computed(() => {
  const h = now.value.getHours()
  return h < 12 ? { text: 'Good morning', icon: Sunrise } : h < 17 ? { text: 'Good afternoon', icon: Sun } : { text: 'Good evening', icon: Moon }
})
const timeStr = computed(() => now.value.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }))
const dateStr = computed(() => now.value.toLocaleDateString([], { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }))

// denomination counter (PKR notes and coins)
const NOTES = [5000, 1000, 500, 100, 50, 20, 10, 5, 2, 1]
const showNotes = ref(false)
const notes = ref(Object.fromEntries(NOTES.map((n) => [n, ''])))
const notesTotal = computed(() => NOTES.reduce((a, n) => a + n * Number(notes.value[n] || 0), 0))
function applyNotes() { if (cashMode.value) amounts.value[cashMode.value] = notesTotal.value }

const last = computed(() => sh.value.last_closing)
const lastCash = computed(() => (last.value && cashMode.value ? last.value.counted?.[cashMode.value] || 0 : 0))
function useLast() { if (cashMode.value) amounts.value[cashMode.value] = lastCash.value }

const total = computed(() => Object.values(amounts.value).reduce((a, v) => a + Number(v || 0), 0))
const needAmount = computed(() => s.settings.require_opening_amount && total.value <= 0)

async function open() {
  if (needAmount.value) return toast('Enter the opening cash amount', 'error')
  busy.value = true
  try {
    const balances = Object.entries(amounts.value).map(([mode_of_payment, opening_amount]) => ({ mode_of_payment, opening_amount: Number(opening_amount || 0) }))
    s.shift = await api.openShift(s.profileName, balances)
    toast(`Shift opened (${s.shift.name})`)
  } catch (e) { toastError(e) } finally { busy.value = false }
}
</script>

<template>
  <div class="flex min-h-full items-center justify-center p-4 sm:p-6">
    <!-- POS Settings in POS Invoice mode -->
    <div v-if="sh.settings_error" class="card w-full max-w-md p-6">
      <div class="mb-3 flex items-center gap-2 font-semibold text-rose-700"><AlertTriangle class="h-5 w-5" /> Setup needed</div>
      <p class="text-sm text-slate-600">{{ sh.settings_error }}</p>
    </div>

    <!-- someone else is working on this counter -->
    <div v-else-if="sh.open && !sh.is_mine" class="card w-full max-w-md overflow-hidden">
      <div class="flex items-center gap-3 bg-amber-50 px-6 py-5">
        <span class="rounded-full bg-amber-100 p-2.5"><Lock class="h-5 w-5 text-amber-700" /></span>
        <div><div class="font-semibold text-slate-900">Counter in use</div><div class="text-sm text-slate-600">{{ s.profile.name }}</div></div>
      </div>
      <div class="space-y-4 p-6">
        <p class="text-sm text-slate-600">Open by <b>{{ sh.user_name }}</b> since {{ fmtDate(sh.period_start_date) }} {{ sh.period_start_date.slice(11, 16) }}.
          They need to close their shift before you can bill here.</p>
        <button v-if="sh.can_close" class="btn-secondary w-full" @click="router.push('/shift')">Close their shift</button>
        <button v-if="s.profiles.length > 1" class="btn-ghost w-full" @click="s.clearProfile()">Use another counter</button>
      </div>
    </div>

    <!-- my shift from an earlier day -->
    <div v-else-if="sh.open && sh.outdated" class="card w-full max-w-md overflow-hidden">
      <div class="flex items-center gap-3 bg-amber-50 px-6 py-5">
        <span class="rounded-full bg-amber-100 p-2.5"><AlertTriangle class="h-5 w-5 text-amber-700" /></span>
        <div><div class="font-semibold text-slate-900">Old shift still open</div><div class="text-sm text-slate-600">{{ fmtDate(sh.period_start_date) }}</div></div>
      </div>
      <div class="space-y-4 p-6">
        <p class="text-sm text-slate-600">Your shift from <b>{{ fmtDate(sh.period_start_date) }}</b> was not closed. Close it first, then open today's shift.</p>
        <button class="btn-primary w-full" @click="router.push('/shift')"><Wallet class="h-4 w-4" /> Go to closing</button>
      </div>
    </div>

    <!-- open a new shift -->
    <div v-else class="card grid w-full max-w-4xl overflow-hidden md:grid-cols-[19rem_1fr]">
      <!-- left: who / where / when -->
      <div class="on-brand relative flex flex-col justify-between gap-6 bg-gradient-to-br from-brand-700 via-brand-600 to-brand-400 p-6 text-white">
        <div>
          <div class="flex items-center gap-2 text-sm text-white/80"><component :is="greeting.icon" class="h-4 w-4" /> {{ greeting.text }}</div>
          <div class="mt-1 text-2xl font-semibold">{{ s.fullName }}</div>
        </div>
        <div>
          <div class="text-5xl font-bold tabular-nums tracking-tight">{{ timeStr }}</div>
          <div class="mt-1 text-sm text-white/80">{{ dateStr }}</div>
        </div>
        <div class="space-y-3 text-sm">
          <div class="flex items-center gap-2 rounded-lg bg-white/10 px-3 py-2"><Store class="h-4 w-4 shrink-0" />
            <div class="min-w-0"><div class="truncate font-medium">{{ s.profile.name }}</div><div class="truncate text-xs text-white/70">{{ s.profile.company_name }} · {{ s.profile.warehouse }}</div></div>
          </div>
          <div v-if="last" class="flex items-start gap-2 rounded-lg bg-white/10 px-3 py-2"><History class="mt-0.5 h-4 w-4 shrink-0" />
            <div class="min-w-0 text-xs text-white/85">
              Last shift closed by <b>{{ last.user_name }}</b><br />{{ fmtDate(last.period_end_date) }} {{ last.period_end_date.slice(11, 16) }}
              <template v-if="lastCash"> · cash counted {{ money(lastCash) }}</template>
            </div>
          </div>
        </div>
      </div>

      <!-- right: opening float -->
      <form class="flex flex-col p-6" @submit.prevent="open">
        <h2 class="text-lg font-semibold text-slate-900">Open shift</h2>
        <p class="mb-5 text-sm text-slate-500">Count the money in the drawer and enter the opening float. This creates a POS Opening Entry in ERPNext.</p>

        <div class="space-y-3">
          <div v-for="p in s.profile.payments" :key="p.mode_of_payment" class="rounded-xl ring-1 ring-slate-200">
            <div class="flex items-center gap-3 p-3">
              <div class="w-28 shrink-0">
                <div class="text-sm font-medium">{{ p.mode_of_payment }}</div>
                <div class="text-[11px] text-slate-400">{{ p.type || 'Payment' }}</div>
              </div>
              <input v-model.number="amounts[p.mode_of_payment]" type="number" min="0" step="any" class="input h-11 text-right text-lg font-semibold" @focus="$event.target.select()" />
            </div>
            <div v-if="p.mode_of_payment === cashMode" class="flex flex-wrap gap-2 border-t border-slate-100 px-3 py-2">
              <button type="button" class="btn-ghost py-1 text-xs" @click="showNotes = !showNotes"><Calculator class="h-3.5 w-3.5" /> {{ showNotes ? 'Hide' : 'Count' }} notes</button>
              <button v-if="lastCash" type="button" class="btn-ghost py-1 text-xs" @click="useLast"><History class="h-3.5 w-3.5" /> Use last closing ({{ money(lastCash) }})</button>
            </div>
            <div v-if="showNotes && p.mode_of_payment === cashMode" class="border-t border-slate-100 bg-slate-50 p-3">
              <div class="grid grid-cols-2 gap-2 sm:grid-cols-5">
                <label v-for="n in NOTES" :key="n" class="flex items-center gap-1.5 rounded-lg bg-white px-2 py-1.5 ring-1 ring-slate-200">
                  <span class="w-10 text-right text-xs font-semibold text-slate-600">{{ n }}</span><span class="text-xs text-slate-400">×</span>
                  <input v-model="notes[n]" type="number" min="0" class="w-full border-0 bg-transparent p-0 text-right text-sm outline-none" placeholder="0" @input="applyNotes" />
                </label>
              </div>
              <div class="mt-2 text-right text-xs text-slate-500">Counted: <b class="text-slate-800">{{ money(notesTotal) }}</b></div>
            </div>
          </div>
        </div>

        <div class="mt-auto pt-6">
          <div class="mb-3 flex items-center justify-between rounded-xl bg-slate-900 px-4 py-3 text-white">
            <span class="text-sm text-slate-300">Total opening float</span>
            <span class="text-2xl font-bold tabular-nums">{{ money(total) }}</span>
          </div>
          <p v-if="needAmount" class="mb-2 text-xs text-amber-700">An opening cash amount is required on this counter.</p>
          <button class="btn-primary h-12 w-full text-base" :disabled="busy || needAmount">
            <Loader2 v-if="busy" class="h-4 w-4 animate-spin" /> Open shift &amp; start billing <ArrowRight v-if="!busy" class="h-4 w-4" />
          </button>
        </div>
      </form>
    </div>
  </div>
</template>
