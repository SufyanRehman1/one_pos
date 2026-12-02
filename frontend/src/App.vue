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
  ShoppingCart, ShoppingBag, ReceiptText, Wallet, Boxes, Package, Tags, Truck, BarChart3,
  LogOut, Store, ChevronDown, Menu, LayoutGrid, Loader2, Barcode, Settings,
  Sun, Moon, Monitor, PanelLeftClose, PanelLeftOpen, Maximize2, Volume2, VolumeX,
} from 'lucide-vue-next'

const s = useSession()
const route = useRoute()
const mobileNav = ref(false)
const userMenu = ref(false)

const groups = [
  { label: 'Sell', items: [
    { to: '/pos', label: 'Billing', icon: ShoppingCart },
    { to: '/invoices', label: 'Invoices', icon: ReceiptText },
    { to: '/shift', label: 'Shift', icon: Wallet },
  ] },
  { label: 'Inventory', items: [
    { to: '/stock', label: 'Stock', icon: Boxes },
    { to: '/items', label: 'Items', icon: Package, manager: true },
    { to: '/pricing', label: 'Pricing', icon: Tags, manager: true },
    { to: '/labels', label: 'Labels', icon: Barcode, manager: true },
    { to: '/purchase', label: 'Purchase', icon: Truck, manager: true },
  ] },
  { label: 'Admin', items: [
    { to: '/reports', label: 'Reports', icon: BarChart3, manager: true },
    { to: '/settings', label: 'Settings', icon: Settings, manager: true },
  ] },
]
const visibleGroups = computed(() => groups
  .map((g) => ({ ...g, items: g.items.filter((n) => !n.manager || s.isManager) }))
  .filter((g) => g.items.length))
const collapsed = computed(() => ui.sidebarCollapsed && !mobileNav.value)
const themeIcon = computed(() => (ui.theme === 'dark' ? Moon : ui.theme === 'system' ? Monitor : Sun))
const themeLabel = computed(() => ({ light: 'Light', dark: 'Dark', system: 'System' })[ui.theme])
const shiftOpen = computed(() => s.shift?.open && s.shift?.is_mine)

// brand colour comes from One POS Settings
watch(() => s.settings?.theme_color, (c) => { if (c) applyBrand(c) }, { immediate: true })

// counter mode only makes sense on the billing screen
watch(() => route.path, (p) => { ui.showCost = false; if (ui.counterMode && p !== '/pos') exitCounterMode() })

async function pickProfile(p) {
  try { await s.selectProfile(p) } catch (e) { s.error = e.message }
}

function logout() {
  fetch('/api/method/logout', { method: 'POST', credentials: 'include' }).finally(() => (window.location.href = '/login'))
}
</script>

<template>
  <div v-if="!s.ready" class="flex h-full items-center justify-center text-slate-500">
    <Loader2 class="mr-2 h-5 w-5 animate-spin" /> Loading One POS…
  </div>

  <div v-else-if="s.error && !s.profile" class="flex h-full items-center justify-center p-6">
    <div class="card max-w-md p-6 text-center">
      <h2 class="mb-2 text-lg font-semibold text-rose-700">Unable to start One POS</h2>
      <p class="mb-4 text-sm text-slate-600">{{ s.error }}</p>
      <a href="/app" class="btn-secondary">Go to desk</a>
    </div>
  </div>

  <!-- POS Profile picker -->
  <div v-else-if="!s.profile" class="flex h-full items-center justify-center p-6">
    <div class="card w-full max-w-md p-6">
      <div class="mb-5 flex items-center gap-3">
        <img src="/assets/one_pos/logo.svg" class="h-10 w-10" alt="" />
        <div>
          <h1 class="text-lg font-semibold">Welcome, {{ s.fullName }}</h1>
          <p class="text-sm text-slate-500">Select the counter (POS Profile) to work on</p>
        </div>
      </div>
      <div v-if="!s.profiles.length" class="rounded-lg bg-amber-50 p-4 text-sm text-amber-800">
        No POS Profile is assigned to you. Ask your manager to add you under
        <b>POS Profile → Applicable for Users</b>.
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
      <div class="flex h-14 items-center gap-2.5 px-4">
        <span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-brand-600 text-white shadow-sm"><ShoppingBag class="h-[18px] w-[18px]" /></span>
        <div v-if="!collapsed" class="min-w-0 leading-tight">
          <div class="font-semibold text-white">One POS</div>
          <div class="truncate text-xs sb-muted">{{ s.profile.company_name }}</div>
        </div>
      </div>
      <nav class="flex-1 space-y-4 px-3 py-2" :class="collapsed ? 'overflow-visible' : 'overflow-y-auto'">
        <div v-for="g in visibleGroups" :key="g.label">
          <div v-if="!collapsed" class="mb-1 px-2 text-[10px] font-semibold uppercase tracking-[0.12em] sb-muted">{{ g.label }}</div>
          <div v-else class="mx-auto mb-2 h-px w-6 sb-divider" />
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
      <SalesTodayWidget v-if="s.isManager && !collapsed" class="mx-3 mb-3" />
      <div class="space-y-1 border-t sb-border p-3">
        <a href="/app" class="sb-link flex items-center gap-3 rounded-lg px-2.5 py-2 text-sm" :class="collapsed ? 'justify-center' : ''" :title="collapsed ? 'ERPNext Desk' : ''">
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
      <header v-if="!ui.counterMode" class="flex h-14 shrink-0 items-center justify-between border-b border-slate-200 bg-white px-4">
        <div class="flex items-center gap-3">
          <button class="btn-ghost p-1.5 lg:hidden" @click="mobileNav = true"><Menu class="h-5 w-5" /></button>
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
          <NotificationsBell />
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
                <span class="block text-xs text-slate-500">{{ s.isManager ? 'Manager' : 'Cashier' }}</span>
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
/* sidebar keeps its own dark palette in both themes */
.sb { background: #0b1220; color: #a9b4c6; }
html.dark .sb { background: #080d17; border-right: 1px solid #1c2537; }
.sb-muted { color: #6f7c93; }
.sb-border { border-color: #1c2537; }
.sb-divider { background: #1c2537; }
.sb-link { color: #a9b4c6; transition: background .15s, color .15s; }
.sb-link:hover { background: #162036; color: #fff; }
.sb-active, .sb-active:hover { background: var(--color-brand-600); color: #fff; box-shadow: 0 2px 10px rgb(var(--b-rgb, 59 130 246) / .4); }
.sb-tip { position: absolute; left: calc(100% + 10px); white-space: nowrap; background: #0b1220; color: #fff; font-size: 12px; padding: 4px 8px; border-radius: 6px; opacity: 0; pointer-events: none; transform: translateX(-4px); transition: all .12s; box-shadow: 0 4px 12px rgb(0 0 0 / .3); z-index: 50; }
.sb-link:hover .sb-tip { opacity: 1; transform: none; }
</style>
