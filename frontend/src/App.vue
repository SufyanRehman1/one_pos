<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useSession } from '@/stores/session'
import { ui, cycleTheme, exitCounterMode, enterCounterMode, applyBrand } from '@/stores/ui'
import NotificationsBell from '@/components/NotificationsBell.vue'
import SalesTodayWidget from '@/components/SalesTodayWidget.vue'
import Toasts from '@/components/Toasts.vue'
import AppDialog from '@/components/AppDialog.vue'
import CounterBar from '@/components/CounterBar.vue'
import PosActions from '@/components/PosActions.vue'
import { posBar } from '@/stores/posBar'
import {
  ShoppingCart, ReceiptText, Wallet, Boxes, Package, Tags, Truck, BarChart3,
  LogOut, Store, ChevronDown, Menu, LayoutGrid, Loader2, Barcode, Settings,
  Sun, Moon, Monitor, PanelLeftClose, PanelLeftOpen, Maximize2, Volume2, VolumeX, Users, KeyRound, LayoutDashboard,
} from 'lucide-vue-next'

const s = useSession()
const route = useRoute()
// full logo (light backgrounds): the shop's own logo if uploaded, else One POS
const brandLogo = computed(() => (s.brand?.custom_logo ? s.brand.mark : '/assets/one_pos/brand/onepos-logo.png'))
const mobileNav = ref(false)
const userMenu = ref(false)

// roles: who sees the link (same lists as router.js)
const SELL = ['cashier', 'manager']
const VIEW = ['manager', 'executive']
const MANAGER = ['manager']
const groups = [
  { label: '', items: [
    { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard, roles: ['cashier', 'manager', 'executive'] },
  ] },
  { label: 'Sell', items: [
    { to: '/pos', label: 'Billing', icon: ShoppingCart, roles: SELL },
    { to: '/invoices', label: 'Invoices', icon: ReceiptText, roles: SELL },
    { to: '/shift', label: 'Shift', icon: Wallet, roles: SELL },
  ] },
  { label: 'Inventory', items: [
    { to: '/stock', label: 'Stock', icon: Boxes, roles: MANAGER, feature: 'stock' },
    { to: '/items', label: 'Items', icon: Package, roles: MANAGER, feature: 'items' },
    { to: '/pricing', label: 'Pricing', icon: Tags, roles: MANAGER, feature: 'pricing' },
    { to: '/labels', label: 'Labels', icon: Barcode, roles: MANAGER, feature: 'labels' },
    { to: '/purchase', label: 'Purchase', icon: Truck, roles: MANAGER, feature: 'purchase' },
  ] },
  { label: 'Insights', items: [
    { to: '/reports', label: 'Reports', icon: BarChart3, roles: VIEW },
  ] },
  { label: 'Admin', items: [
    { to: '/settings', label: 'Settings', icon: Settings, roles: MANAGER },
  ] },
]
const visibleGroups = computed(() => groups
  .map((g) => ({ ...g, items: g.items.filter((n) => s.canOpen(n)) }))
  .filter((g) => g.items.length))
const collapsed = computed(() => ui.sidebarCollapsed && !mobileNav.value)
const themeIcon = computed(() => (ui.theme === 'dark' ? Moon : ui.theme === 'system' ? Monitor : Sun))
const themeLabel = computed(() => ({ light: 'Light', dark: 'Dark', system: 'System' })[ui.theme])
const shiftOpen = computed(() => s.shift?.open && s.shift?.is_mine)

// brand colour comes from One POS Settings
watch(() => s.settings?.theme_color || s.brand?.colour, (c) => { if (c) applyBrand(c) }, { immediate: true })

// counter mode only makes sense on the billing screen
watch(() => route.path, (p) => { ui.showCost = false; if (ui.counterMode && p !== '/pos') exitCounterMode() })

function goPassword() { window.location.href = '/update-password' }

async function pickProfile(p) {
  try { await s.selectProfile(p) } catch (e) { s.error = e.message }
}

function logout() {
  fetch('/api/method/logout', { method: 'POST', credentials: 'include', headers: { 'X-Frappe-CSRF-Token': window.csrf_token || '' } })
    .finally(() => (window.location.href = '/login'))
}
</script>

<template>
  <div v-if="!s.ready" class="flex h-full flex-col items-center justify-center gap-5 text-slate-500">
    <img src="/assets/one_pos/brand/onepos-mark.png" class="h-16 w-auto animate-pulse" alt="One POS" />
    <span class="flex items-center text-sm"><Loader2 class="mr-2 h-4 w-4 animate-spin" /> Loading…</span>
  </div>

  <div v-else-if="s.error && !s.profile" class="flex h-full items-center justify-center p-6">
    <div class="card max-w-md p-6 text-center">
      <img :src="brandLogo" class="mx-auto mb-4 h-14 w-auto" alt="" />
      <h2 class="mb-2 text-lg font-semibold text-rose-700">Unable to start One POS</h2>
      <p class="mb-4 text-sm text-slate-600">{{ s.error }}</p>
      <a href="/app" class="btn-secondary">Go to desk</a>
    </div>
  </div>

  <!-- POS Profile picker -->
  <div v-else-if="!s.profile" class="flex h-full items-center justify-center p-6">
    <div class="card w-full max-w-md p-6">
      <img :src="brandLogo" class="mx-auto mb-5 h-20 w-auto" alt="" />
      <div class="mb-5 flex items-center gap-3">
        <div>
          <h1 class="text-lg font-semibold">Welcome, {{ s.fullName }}</h1>
          <p class="text-sm text-slate-500">{{ s.isExecutive ? 'Select the counter whose reports you want to see' : 'Select the counter (POS Profile) to work on' }}</p>
        </div>
      </div>
      <div v-if="!s.profiles.length" class="rounded-lg bg-amber-50 p-4 text-sm text-amber-800">
        No counter is assigned to you yet. Ask your manager to add one for you in
        <b>One POS → Users</b>.
      </div>
      <div class="space-y-2">
        <button v-for="p in s.profiles" :key="p" class="flex w-full items-center gap-3 rounded-lg border border-slate-200 p-3 text-left hover:border-brand-500 hover:bg-brand-50"
          @click="pickProfile(p)">
          <Store class="h-5 w-5 text-brand-600" /> <span class="font-medium">{{ p }}</span>
        </button>
      </div>
    </div>
  </div>

  <!-- Main layout -->
  <div v-else class="flex h-full">
    <aside v-if="!ui.counterMode"
      class="sb fixed inset-y-0 left-0 z-30 flex flex-col transition-all duration-200 lg:static lg:translate-x-0"
      :class="[mobileNav ? 'translate-x-0' : '-translate-x-full', collapsed ? 'w-[4.5rem]' : 'w-60']">
      <!-- brand -->
      <div class="sb-brand" :class="collapsed ? 'justify-center px-2' : 'px-4'">
        <img v-if="s.brand.custom_logo" :src="s.brand.mark" class="h-10 w-10 shrink-0 rounded-xl bg-white object-contain p-1" alt="" />
        <img v-else src="/assets/one_pos/brand/onepos-mark.png" class="shrink-0 drop-shadow-[0_4px_12px_rgb(17_173_134/0.35)]" :class="collapsed ? 'h-8 w-auto' : 'h-10 w-auto'" alt="OnePOS" />
        <div v-if="!collapsed" class="min-w-0 leading-tight">
          <div v-if="!s.brand.name || ['One POS', 'OnePOS'].includes(s.brand.name)" class="text-[20px] font-extrabold tracking-tight text-white">One<span class="brand-grad">POS</span></div>
          <div v-else class="truncate text-[17px] font-bold text-white">{{ s.brand.name }}</div>
          <div class="mt-0.5 flex items-center gap-1 truncate text-[11px] font-medium sb-muted"><Store class="h-3 w-3 shrink-0" /><span class="truncate">{{ s.profile.company_name }}</span></div>
        </div>
      </div>
      <nav class="flex-1 space-y-4 px-3 py-2" :class="collapsed ? 'overflow-visible' : 'overflow-y-auto'">
        <div v-for="g in visibleGroups" :key="g.label">
          <div v-if="!collapsed && g.label" class="mb-1 px-2 text-[10px] font-semibold uppercase tracking-[0.12em] sb-muted">{{ g.label }}</div>
          <div v-else-if="g.label" class="mx-auto mb-2 h-px w-6 sb-divider" />
          <RouterLink v-for="n in g.items" :key="n.to" :to="n.to" :title="collapsed ? n.label : ''" @click="mobileNav = false"
            class="sb-link group relative mb-0.5 flex items-center gap-3 rounded-lg px-2.5 py-2 text-sm font-medium"
            :class="collapsed ? 'justify-center' : ''" active-class="sb-active">
            <component :is="n.icon" class="h-[18px] w-[18px] shrink-0" />
            <span v-if="!collapsed" class="truncate">{{ n.label }}</span>
            <span v-if="n.to === '/shift' && shiftOpen" class="absolute h-2 w-2 rounded-full bg-emerald-400" :class="collapsed ? 'right-2 top-2' : 'right-3'" title="Shift open" />
            <span v-if="collapsed" class="sb-tip">{{ n.label }}</span>
          </RouterLink>
        </div>
      </nav>
      <SalesTodayWidget v-if="s.isManager && !collapsed" class="mx-3 mb-3 hidden [@media(min-height:960px)]:block" />
      <div class="space-y-1 border-t sb-border p-3">
        <a v-if="s.deskAccess" href="/desk" class="sb-link flex items-center gap-3 rounded-lg px-2.5 py-2 text-sm" :class="collapsed ? 'justify-center' : ''" :title="collapsed ? 'ERPNext Desk' : ''">
          <LayoutGrid class="h-4 w-4 shrink-0" /><span v-if="!collapsed">ERPNext Desk</span>
        </a>
        <button class="sb-link hidden w-full items-center gap-3 rounded-lg px-2.5 py-2 text-sm lg:flex" :class="collapsed ? 'justify-center' : ''"
          :title="collapsed ? 'Expand sidebar' : 'Collapse sidebar'" @click="ui.sidebarCollapsed = !ui.sidebarCollapsed">
          <PanelLeftOpen v-if="collapsed" class="h-4 w-4" /><template v-else><PanelLeftClose class="h-4 w-4" /><span>Collapse</span></template>
        </button>
      </div>
    </aside>
    <div v-if="mobileNav" class="fixed inset-0 z-20 bg-black/40 lg:hidden" @click="mobileNav = false" />

    <div class="flex min-w-0 flex-1 flex-col">
      <header v-if="!ui.counterMode" class="sticky top-0 z-20 flex h-14 shrink-0 items-center justify-between border-b border-slate-200/80 bg-white/90 px-4 backdrop-blur">
        <div class="flex items-center gap-3">
          <button class="btn-ghost min-h-0 p-1.5 lg:hidden" aria-label="Menu" @click="mobileNav = true"><Menu class="h-5 w-5" /></button>
          <img v-if="!s.brand.custom_logo" src="/assets/one_pos/brand/onepos-mark.png" class="h-7 w-auto lg:hidden" alt="" />
          <h1 class="text-base font-semibold text-slate-900">{{ route.meta.title }}</h1>
          <template v-if="posBar.visible && route.path === '/pos'">
            <span class="mx-1 h-6 w-px bg-slate-200" />
            <PosActions />
          </template>
        </div>
        <div class="flex items-center gap-1.5">
          <button v-if="route.path === '/pos' && s.canBill" class="btn-ghost hidden p-2 sm:inline-flex" title="Counter mode (full screen)" @click="enterCounterMode">
            <Maximize2 class="h-[18px] w-[18px]" />
          </button>
          <NotificationsBell v-if="s.canSell" />
          <button class="btn-ghost p-2" :title="`Theme: ${themeLabel} (click to change)`" @click="cycleTheme">
            <component :is="themeIcon" class="h-[18px] w-[18px]" />
          </button>
          <button v-if="s.profiles.length > 1" class="btn-secondary ml-1 py-1.5" title="Change counter" @click="s.clearProfile()">
            <Store class="h-4 w-4" /> <span class="hidden sm:inline">{{ s.profile.name }}</span>
          </button>
          <span v-else class="ml-1 hidden items-center gap-1.5 text-sm text-slate-500 sm:flex"><Store class="h-4 w-4" /> {{ s.profile.name }}</span>
          <div class="relative ml-1">
            <button class="flex items-center gap-2 rounded-lg px-2 py-1.5 hover:bg-slate-100" @click="userMenu = !userMenu" @blur="userMenu = false">
              <span class="flex h-8 w-8 items-center justify-center rounded-full bg-brand-100 text-sm font-semibold text-brand-800">
                {{ (s.fullName || '?').slice(0, 1).toUpperCase() }}
              </span>
              <span class="hidden text-left text-sm leading-tight md:block">
                <span class="block font-medium text-slate-900">{{ s.fullName }}</span>
                <span class="block text-xs text-slate-500">{{ s.roleLabel }}</span>
              </span>
              <ChevronDown class="h-4 w-4 text-slate-400" />
            </button>
            <div v-if="userMenu" class="absolute right-0 z-30 mt-1 w-52 rounded-xl bg-white py-1 shadow-lg ring-1 ring-slate-200">
              <button class="flex w-full items-center gap-2 px-3 py-2 text-sm text-slate-700 hover:bg-slate-50" @mousedown.prevent="cycleTheme">
                <component :is="themeIcon" class="h-4 w-4" /> Theme: {{ themeLabel }}
              </button>
              <button class="flex w-full items-center gap-2 px-3 py-2 text-sm text-slate-700 hover:bg-slate-50" @mousedown.prevent="ui.sound = !ui.sound">
                <Volume2 v-if="ui.sound" class="h-4 w-4" /><VolumeX v-else class="h-4 w-4" /> Scan sound: {{ ui.sound ? 'On' : 'Off' }}
              </button>
              <div class="my-1 border-t border-slate-100" />
              <a href="/update-password" class="flex w-full items-center gap-2 px-3 py-2 text-sm text-slate-700 hover:bg-slate-50" @mousedown.prevent="goPassword">
                <KeyRound class="h-4 w-4" /> Change password
              </a>
              <button class="flex w-full items-center gap-2 px-3 py-2 text-sm text-rose-600 hover:bg-slate-50" @mousedown.prevent="logout">
                <LogOut class="h-4 w-4" /> Log out
              </button>
            </div>
          </div>
        </div>
      </header>
      <CounterBar v-if="ui.counterMode" />
      <main class="min-h-0 flex-1 overflow-y-auto">
        <RouterView v-slot="{ Component }">
          <KeepAlive include="PosView"><component :is="Component" :key="s.profile.name" /></KeepAlive>
        </RouterView>
      </main>
    </div>
  </div>
  <Toasts />
  <AppDialog />
</template>

<style>
.sb-brand { display: flex; align-items: center; gap: 12px; height: 72px; flex-shrink: 0; border-bottom: 1px solid #17282d; margin-bottom: 10px; background: linear-gradient(180deg, rgb(17 173 134 / .08), transparent); }
.brand-grad { background: linear-gradient(90deg, #19d3c5, #10b48a 50%, #3fd06b); -webkit-background-clip: text; background-clip: text; color: transparent; }
/* sidebar keeps its own dark palette in both themes */
.sb { background: #08141a; color: #a9b8c2; }
html.dark .sb { background: #060f13; border-right: 1px solid #17282d; }
.sb-muted { color: #6f7c93; }
.sb-border { border-color: #17282d; }
.sb-divider { background: #17282d; }
.sb-link { color: #a9b4c6; transition: background .15s, color .15s; }
.sb-link:hover { background: #10242b; color: #fff; }
.sb-active, .sb-active:hover { background: var(--color-brand-600); color: #fff; box-shadow: 0 2px 10px rgb(var(--b-rgb, 17 173 134) / .4); }
.sb-tip { position: absolute; left: calc(100% + 10px); white-space: nowrap; background: #08141a; color: #fff; font-size: 12px; padding: 4px 8px; border-radius: 6px; opacity: 0; pointer-events: none; transform: translateX(-4px); transition: all .12s; box-shadow: 0 4px 12px rgb(0 0 0 / .3); z-index: 50; }
.sb-link:hover .sb-tip { opacity: 1; transform: none; }
</style>
