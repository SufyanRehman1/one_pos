<script setup>
import { computed, onMounted, ref } from 'vue'
import { api } from '@/api'
import { useSession } from '@/stores/session'
import { toast, toastError } from '@/stores/toast'
import { confirmDialog } from '@/stores/dialog'
import Modal from '@/components/Modal.vue'
import {
  Plus, Search, Loader2, Pencil, Lock, UserRound, ShieldCheck, Eye, EyeOff, Wand2, Mail, Store, RefreshCw,
  ShoppingCart, BarChart3, Crown, Users as UsersIcon, AlertTriangle, Package, Boxes, Truck, Tags, Barcode, Undo2, Percent, Wallet,
} from 'lucide-vue-next'

const props = defineProps({ embedded: Boolean }) // shown inside Settings
const s = useSession()
const rows = ref([])
const opts = ref({ roles: ['cashier', 'executive'], counters: [], email_ready: false })
const loading = ref(true)
const error = ref('')
const q = ref('')
const roleFilter = ref('')
const editing = ref(null)
const saving = ref(false)
const showPw = ref(false)
const busyRow = ref('')

const ROLES = {
  cashier: { label: 'Cashier', icon: ShoppingCart, badge: 'bg-sky-50 text-sky-700', text: 'Billing, own shift and own sales. No cost price, profit, reports or settings.' },
  executive: { label: 'Executive', icon: BarChart3, badge: 'bg-violet-50 text-violet-700', text: 'View-only dashboard and reports. Cannot bill or change anything.' },
  manager: { label: 'Manager', icon: Crown, badge: 'bg-amber-50 text-amber-700', text: 'Everything in One POS, including users and settings.' },
}

// what a cashier may do (One POS User Access); billing, own shift and own bills are always on
const ACCESS = [
  { group: 'Screens', items: [
    { key: 'items', label: 'Items', icon: Package, text: 'Add and edit items' },
    { key: 'stock', label: 'Stock', icon: Boxes, text: 'Balance, count, transfer' },
    { key: 'purchase', label: 'Purchase', icon: Truck, text: 'Supplier bills' },
    { key: 'pricing', label: 'Pricing', icon: Tags, text: 'Selling prices' },
    { key: 'labels', label: 'Labels', icon: Barcode, text: 'Barcode labels' },
  ] },
  { group: 'Billing', items: [
    { key: 'return', label: 'Returns & exchange', icon: Undo2, text: 'Any bill of the shop' },
    { key: 'discount', label: 'Discounts', icon: Percent, text: 'Item and bill discount' },
    { key: 'expense', label: 'Expenses', icon: Wallet, text: 'Petty cash' },
  ] },
]
const ACCESS_KEYS = ACCESS.flatMap((g) => g.items.map((i) => i.key))
const PRESETS = {
  basic: { label: 'Billing only', set: { items: 0, stock: 0, purchase: 0, pricing: 0, labels: 0, return: 0, discount: 0, expense: 0 } },
  standard: { label: 'Standard', set: { items: 0, stock: 1, purchase: 0, pricing: 0, labels: 1, return: 1, discount: 1, expense: 1 } },
  full: { label: 'Everything', set: { items: 1, stock: 1, purchase: 1, pricing: 1, labels: 1, return: 1, discount: 1, expense: 1 } },
}
function applyPreset(k) { Object.assign(editing.value.access, PRESETS[k].set) }
const accessCount = (a) => ACCESS_KEYS.filter((k) => a?.[k]).length
function accessOf(a) { return Object.fromEntries([...ACCESS_KEYS.map((k) => [k, a?.[k] ? 1 : 0]), ['max_discount', Number(a?.max_discount || 0)]]) }

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [o, list] = await Promise.all([api.userOptions(), api.users()])
    opts.value = o
    rows.value = list
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}
onMounted(load)

const counts = computed(() => ({
  active: rows.value.filter((r) => r.enabled).length,
  cashier: rows.value.filter((r) => r.role === 'cashier').length,
  executive: rows.value.filter((r) => r.role === 'executive').length,
  manager: rows.value.filter((r) => r.role === 'manager').length,
  off: rows.value.filter((r) => !r.enabled).length,
}))
const filtered = computed(() => {
  const t = q.value.trim().toLowerCase()
  return rows.value.filter((r) => (!roleFilter.value || (roleFilter.value === 'off' ? !r.enabled : r.role === roleFilter.value))
    && (!t || `${r.full_name} ${r.email} ${r.mobile_no}`.toLowerCase().includes(t)))
})

function ago(v) {
  if (!v) return 'Never'
  const d = new Date(v.replace(' ', 'T'))
  const sec = (Date.now() - d.getTime()) / 1000
  if (sec < 90) return 'Just now'
  if (sec < 3600) return `${Math.round(sec / 60)} min ago`
  if (sec < 86400) return `${Math.round(sec / 3600)} h ago`
  if (sec < 86400 * 30) return `${Math.round(sec / 86400)} days ago`
  return d.toLocaleDateString()
}
function initials(n) { return (n || '?').split(/\s+/).map((w) => w[0]).slice(0, 2).join('').toUpperCase() }

function addNew() {
  showPw.value = true
  editing.value = {
    name: null, full_name: '', email: '', mobile_no: '', role: 'cashier', enabled: 1, password: '', send_welcome: 0,
    counters: opts.value.counters.length === 1 ? [...opts.value.counters] : [],
    access: accessOf(opts.value.default_access),
  }
}
function edit(r) {
  showPw.value = false
  editing.value = { ...r, counters: [...r.counters], password: '', access: accessOf(r.access) }
}
function genPassword() {
  const sets = ['ABCDEFGHJKLMNPQRSTUVWXYZ', 'abcdefghijkmnpqrstuvwxyz', '23456789', '@#$%&*!?']
  const pick = (set) => set[crypto.getRandomValues(new Uint32Array(1))[0] % set.length]
  const chars = [...sets.map(pick), ...Array.from({ length: 8 }, () => pick(sets.join('')))]
  for (let i = chars.length - 1; i > 0; i--) { const j = crypto.getRandomValues(new Uint32Array(1))[0] % (i + 1); [chars[i], chars[j]] = [chars[j], chars[i]] }
  editing.value.password = chars.join('')
  showPw.value = true
}
function toggleCounter(c) {
  const list = editing.value.counters
  const i = list.indexOf(c)
  i >= 0 ? list.splice(i, 1) : list.push(c)
}

const formError = computed(() => {
  const e = editing.value
  if (!e) return ''
  if (!e.full_name.trim()) return 'Enter the person\'s name'
  if (!e.name && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(e.email.trim())) return 'Enter a valid email. It is the login name.'
  if (!e.name && !e.password && !e.send_welcome) return 'Set a password (or send an email invite)'
  if (e.password && e.password.length < 6) return 'The password is too short'
  return ''
})

async function save() {
  if (formError.value) return toast(formError.value, 'error')
  saving.value = true
  try {
    const e = editing.value
    const saved = await api.saveUser({
      name: e.name, full_name: e.full_name, email: e.email, mobile_no: e.mobile_no, role: e.role,
      enabled: e.enabled, counters: e.counters, password: e.password || undefined, send_welcome: e.send_welcome,
      access: e.role === 'cashier' ? e.access : undefined,
    })
    const i = rows.value.findIndex((r) => r.name === saved.name)
    i >= 0 ? rows.value.splice(i, 1, saved) : rows.value.unshift(saved)
    toast(e.name ? `${saved.full_name} updated` : `${saved.full_name} can now sign in`)
    if (e.password && !e.name) toast(`Give ${saved.full_name} the password privately. They can change it after signing in.`)
    editing.value = null
  } catch (err) {
    toastError(err)
  } finally {
    saving.value = false
  }
}

async function toggleEnabled(r) {
  if (!r.can_edit) return
  if (r.enabled && !(await confirmDialog({
    title: `Switch off ${r.full_name}?`, message: 'They will not be able to sign in. Their sales and shifts stay as they are. You can switch them on again any time.', confirmText: 'Switch off', danger: true,
  }))) return
  busyRow.value = r.name
  try {
    const res = await api.setUserEnabled(r.name, !r.enabled)
    r.enabled = res.enabled
    toast(res.enabled ? `${r.full_name} can sign in again` : `${r.full_name} is switched off`)
  } catch (e) { toastError(e) } finally { busyRow.value = '' }
}

async function sendLink(r) {
  try { toast(await api.sendResetLink(r.name)) } catch (e) { toastError(e) }
}
</script>

<template>
  <div :class="embedded ? 'min-w-0' : 'mx-auto max-w-6xl p-4 sm:p-5 lg:p-6'">
    <!-- summary -->
    <div class="mb-4 grid grid-cols-2 gap-3 md:grid-cols-4">
      <button class="stat-card" :class="roleFilter === '' && 'stat-active'" @click="roleFilter = ''">
        <span class="stat-icon bg-emerald-50 text-emerald-600"><UsersIcon class="h-5 w-5" /></span>
        <span><span class="stat-label">Active users</span><span class="stat-value">{{ counts.active }}</span></span>
      </button>
      <button class="stat-card" :class="roleFilter === 'cashier' && 'stat-active'" @click="roleFilter = roleFilter === 'cashier' ? '' : 'cashier'">
        <span class="stat-icon bg-sky-50 text-sky-600"><ShoppingCart class="h-5 w-5" /></span>
        <span><span class="stat-label">Cashiers</span><span class="stat-value">{{ counts.cashier }}</span></span>
      </button>
      <button class="stat-card" :class="roleFilter === 'executive' && 'stat-active'" @click="roleFilter = roleFilter === 'executive' ? '' : 'executive'">
        <span class="stat-icon bg-violet-50 text-violet-600"><BarChart3 class="h-5 w-5" /></span>
        <span><span class="stat-label">Executives</span><span class="stat-value">{{ counts.executive }}</span></span>
      </button>
      <button class="stat-card" :class="roleFilter === 'off' && 'stat-active'" @click="roleFilter = roleFilter === 'off' ? '' : 'off'">
        <span class="stat-icon bg-slate-100 text-slate-500"><Lock class="h-5 w-5" /></span>
        <span><span class="stat-label">Switched off</span><span class="stat-value">{{ counts.off }}</span></span>
      </button>
    </div>

    <div class="mb-4 flex flex-wrap items-center gap-3">
      <div class="relative min-w-60 flex-1">
        <Search class="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
        <input v-model="q" class="input pl-9" placeholder="Search name, email or mobile" />
      </div>
      <button class="btn-secondary" title="Reload" @click="load"><RefreshCw class="h-4 w-4" :class="loading && 'animate-spin'" /></button>
      <button class="btn-primary" @click="addNew"><Plus class="h-4 w-4" /> Add user</button>
    </div>

    <!-- states -->
    <div v-if="loading && !rows.length" class="card flex items-center justify-center p-12 text-slate-500"><Loader2 class="mr-2 h-5 w-5 animate-spin" /> Loading users…</div>
    <div v-else-if="error" class="card flex flex-col items-center gap-3 p-10 text-center">
      <AlertTriangle class="h-8 w-8 text-rose-500" />
      <div class="font-medium text-slate-900">Couldn't load users</div>
      <p class="text-sm text-slate-500">{{ error }}</p>
      <button class="btn-secondary" @click="load"><RefreshCw class="h-4 w-4" /> Try again</button>
    </div>
    <div v-else-if="!filtered.length" class="card flex flex-col items-center gap-3 p-12 text-center">
      <span class="flex h-14 w-14 items-center justify-center rounded-2xl bg-brand-50 text-brand-600"><UserRound class="h-7 w-7" /></span>
      <div class="font-medium text-slate-900">{{ rows.length ? 'No user matches' : 'No users yet' }}</div>
      <p class="max-w-sm text-sm text-slate-500">{{ rows.length ? 'Try another search or filter.' : 'Add your cashiers so they can sign in and bill, and executives who only need to see reports.' }}</p>
      <button v-if="!rows.length" class="btn-primary" @click="addNew"><Plus class="h-4 w-4" /> Add the first user</button>
    </div>

    <!-- list -->
    <div v-else class="card divide-y divide-slate-100">
      <div v-for="r in filtered" :key="r.name" class="flex flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3 md:grid md:grid-cols-[minmax(0,1fr)_7.5rem_10rem_7rem_10rem]" :class="!r.enabled && 'opacity-60'">
        <div class="flex min-w-0 flex-1 basis-full items-center gap-3 md:basis-auto">
          <span class="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-brand-100 text-sm font-semibold text-brand-800">{{ initials(r.full_name) }}</span>
          <div class="min-w-0">
            <div class="flex flex-wrap items-center gap-1.5 font-medium text-slate-900">
              <span class="truncate">{{ r.full_name }}</span>
              <span v-if="r.is_me" class="badge bg-slate-100 text-slate-600">You</span>
              <span v-if="!r.enabled" class="badge bg-slate-100 text-slate-500">Off</span>
            </div>
            <div class="truncate text-xs text-slate-500">{{ r.email }}<span v-if="r.mobile_no"> · {{ r.mobile_no }}</span></div>
          </div>
        </div>
        <div class="md:w-auto">
          <span class="badge gap-1" :class="ROLES[r.role]?.badge"><component :is="ROLES[r.role]?.icon" class="h-3 w-3" />{{ r.is_system_manager ? 'Admin' : ROLES[r.role]?.label }}</span>
        </div>
        <div class="min-w-0 truncate text-xs text-slate-600">
          <template v-if="r.role === 'cashier'">
            <span v-if="r.counters.length" class="flex items-center gap-1"><Store class="h-3.5 w-3.5 text-slate-400" />{{ r.counters.join(', ') }}</span>
            <span v-else class="flex items-center gap-1 text-amber-600"><AlertTriangle class="h-3.5 w-3.5" />No counter</span>
            <span class="mt-0.5 block text-[11px] text-slate-400">Access {{ accessCount(r.access) }}/{{ ACCESS_KEYS.length }}{{ r.own_access ? '' : ' · defaults' }}</span>
          </template>
          <span v-else class="text-slate-400">All counters</span>
        </div>
        <div class="text-xs text-slate-500" :title="r.last_login || ''">Last sign-in<br><span class="text-slate-700">{{ ago(r.last_login) }}</span></div>
        <div class="ml-auto flex items-center justify-end gap-2">
          <template v-if="r.can_edit">
            <button class="relative inline-flex h-6 w-11 shrink-0 items-center rounded-full transition" :class="r.enabled ? 'bg-emerald-500' : 'bg-slate-300'"
              :disabled="busyRow === r.name" :title="r.enabled ? 'Can sign in (click to switch off)' : 'Switched off (click to switch on)'" @click="toggleEnabled(r)">
              <span class="inline-block h-5 w-5 rounded-full bg-white shadow transition" :class="r.enabled ? 'translate-x-5' : 'translate-x-0.5'" />
            </button>
            <button class="btn-secondary px-2.5 py-1.5" @click="edit(r)"><Pencil class="h-4 w-4" /> Edit</button>
          </template>
          <span v-else class="flex items-center gap-1.5 text-xs text-slate-400" :title="r.locked_reason"><Lock class="h-3.5 w-3.5" />{{ r.is_me ? 'Your account' : 'Locked' }}</span>
        </div>
      </div>
    </div>
    <p class="mt-3 flex items-start gap-1.5 text-xs text-slate-500">
      <ShieldCheck class="mt-px h-3.5 w-3.5 shrink-0" />
      {{ s.isAdmin ? 'You can add Cashiers, Executives and Managers.' : 'Managers can add Cashiers and Executives. Managers and System Managers are changed by your system administrator.' }}
    </p>

    <!-- editor -->
    <Modal v-if="editing" :title="editing.name ? `Edit ${editing.full_name}` : 'Add user'" size="lg" @close="editing = null">
      <form class="space-y-4" @submit.prevent="save">
        <div class="grid gap-4 sm:grid-cols-2">
          <div class="sm:col-span-2">
            <label class="label" for="u-name">Full name</label>
            <input id="u-name" v-model="editing.full_name" class="input" autocomplete="off" placeholder="e.g. Ali Raza" />
          </div>
          <div>
            <label class="label" for="u-email">Email (login)</label>
            <input id="u-email" v-model="editing.email" class="input" type="email" autocomplete="off" :disabled="!!editing.name" placeholder="ali@shop.com" />
          </div>
          <div>
            <label class="label" for="u-mobile">Mobile</label>
            <input id="u-mobile" v-model="editing.mobile_no" class="input" inputmode="tel" placeholder="03001234567" />
          </div>
        </div>

        <div>
          <span class="label">Role</span>
          <div class="grid gap-2" :class="opts.roles.length === 3 ? 'sm:grid-cols-3' : 'sm:grid-cols-2'">
            <button v-for="k in opts.roles" :key="k" type="button" class="rounded-xl p-3 text-left ring-1 transition"
              :class="editing.role === k ? 'bg-brand-50 ring-2 ring-brand-500' : 'ring-slate-200 hover:ring-slate-300'" @click="editing.role = k">
              <span class="flex items-center gap-2 font-medium text-slate-900"><component :is="ROLES[k].icon" class="h-4 w-4 text-brand-600" />{{ ROLES[k].label }}</span>
              <span class="mt-1 block text-xs leading-snug text-slate-500">{{ ROLES[k].text }}</span>
            </button>
          </div>
        </div>

        <div v-if="editing.role === 'cashier'">
          <span class="label">Counters this cashier can use</span>
          <div v-if="opts.counters.length" class="flex flex-wrap gap-2">
            <button v-for="c in opts.counters" :key="c" type="button" class="chip" :class="editing.counters.includes(c) && 'chip-active'" @click="toggleCounter(c)">
              <Store class="h-3.5 w-3.5" />{{ c }}
            </button>
          </div>
          <p v-else class="text-sm text-amber-700">No counter (POS Profile) exists yet.</p>
          <p v-if="!editing.counters.length && opts.counters.length" class="mt-1 text-xs text-amber-600">Without a counter they can sign in but can't bill.</p>
        </div>

        <div v-if="editing.role === 'cashier'" class="rounded-xl border border-slate-200 p-4">
          <div class="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div><div class="text-sm font-semibold text-slate-900">What this cashier can do</div><div class="text-xs text-slate-500">Billing, their own shift and own bills are always on.</div></div>
            <div class="seg">
              <button v-for="(p, k) in PRESETS" :key="k" type="button" @click="applyPreset(k)">{{ p.label }}</button>
            </div>
          </div>
          <div v-for="g in ACCESS" :key="g.group" class="mb-3 last:mb-0">
            <div class="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">{{ g.group }}</div>
            <div class="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
              <button v-for="a in g.items" :key="a.key" type="button" class="acc-tile" :class="editing.access[a.key] && 'acc-on'" :aria-pressed="!!editing.access[a.key]" @click="editing.access[a.key] = editing.access[a.key] ? 0 : 1">
                <component :is="a.icon" class="h-4 w-4 shrink-0" />
                <span class="min-w-0 flex-1 text-left"><span class="block text-sm font-medium">{{ a.label }}</span><span class="block truncate text-[11px] opacity-70">{{ a.text }}</span></span>
                <span class="sw" :class="editing.access[a.key] && 'sw-on'"><i /></span>
              </button>
            </div>
          </div>
          <div v-if="editing.access.discount" class="mt-2 flex items-center gap-2 text-sm text-slate-600">
            Highest discount <input v-model.number="editing.access.max_discount" type="number" min="0" max="100" class="input h-9 w-20 py-1 text-right" /> % <span class="text-xs text-slate-400">(0 = the shop limit)</span>
          </div>
        </div>

        <div>
          <label class="label" for="u-pw">{{ editing.name ? 'New password (leave empty to keep the current one)' : 'Password' }}</label>
          <div class="flex gap-2">
            <div class="relative flex-1">
              <input id="u-pw" v-model="editing.password" class="input pr-10 font-mono" :type="showPw ? 'text' : 'password'" autocomplete="new-password" :placeholder="editing.name ? 'Unchanged' : 'At least 8 characters'" />
              <button type="button" class="absolute right-1 top-1 rounded-md p-1.5 text-slate-400 hover:text-slate-700" :title="showPw ? 'Hide' : 'Show'" @click="showPw = !showPw">
                <EyeOff v-if="showPw" class="h-4 w-4" /><Eye v-else class="h-4 w-4" />
              </button>
            </div>
            <button type="button" class="btn-secondary" title="Make a strong password" @click="genPassword"><Wand2 class="h-4 w-4" /> Generate</button>
          </div>
          <p class="mt-1 text-xs text-slate-500">{{ editing.name ? 'Setting a new password signs this user out everywhere.' : 'Tell the user privately. They can change it later from their menu.' }}</p>
          <label v-if="!editing.name && opts.email_ready" class="mt-2 flex items-center gap-2 text-sm text-slate-600">
            <input v-model="editing.send_welcome" type="checkbox" :true-value="1" :false-value="0" /> Email them an invite to set their own password (when no password is given)
          </label>
          <button v-if="editing.name && opts.email_ready" type="button" class="btn-ghost mt-1 px-2 text-sm" @click="sendLink(editing)"><Mail class="h-4 w-4" /> Email a reset link instead</button>
        </div>

        <label class="flex items-center gap-2 text-sm text-slate-700">
          <input v-model="editing.enabled" type="checkbox" :true-value="1" :false-value="0" /> Can sign in (active)
        </label>

        <div class="flex items-center justify-end gap-2 border-t border-slate-100 pt-4">
          <span v-if="formError" class="mr-auto text-xs text-slate-500">{{ formError }}</span>
          <button type="button" class="btn-secondary" @click="editing = null">Cancel</button>
          <button type="submit" class="btn-primary" :disabled="saving || !!formError">
            <Loader2 v-if="saving" class="h-4 w-4 animate-spin" /> {{ editing.name ? 'Save' : 'Add user' }}
          </button>
        </div>
      </form>
    </Modal>
  </div>
</template>

<style scoped>
.acc-tile { display: flex; align-items: center; gap: .6rem; border-radius: .75rem; padding: .55rem .7rem; background: #fff; color: #475569; box-shadow: inset 0 0 0 1px #e2e8f0; transition: all .15s; }
.acc-tile:hover { box-shadow: inset 0 0 0 1px #cbd5e1; }
.acc-on { background: var(--color-brand-50); color: var(--color-brand-800); box-shadow: inset 0 0 0 1.5px var(--color-brand-400); }
.sw { position: relative; width: 2rem; height: 1.15rem; flex-shrink: 0; border-radius: 999px; background: #cbd5e1; transition: background .15s; }
.sw i { position: absolute; top: .15rem; left: .15rem; width: .85rem; height: .85rem; border-radius: 999px; background: #fff; box-shadow: 0 1px 2px rgb(0 0 0 / .2); transition: transform .15s; }
.sw-on { background: var(--color-brand-600); }
.sw-on i { transform: translateX(.85rem); }
</style>
