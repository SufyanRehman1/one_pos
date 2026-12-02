<script setup>
import { ref, onMounted, onBeforeUnmount } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '@/api'
import { useSession } from '@/stores/session'
import { Bell, Clock, PackageX, AlertTriangle, CalendarX, Truck, CheckCircle2 } from 'lucide-vue-next'

const s = useSession()
const router = useRouter()
const items = ref([])
const open = ref(false)
const ICONS = { clock: Clock, 'package-x': PackageX, 'alert-triangle': AlertTriangle, 'calendar-x': CalendarX, truck: Truck }
const TONE = { danger: 'bg-rose-100 text-rose-600', warning: 'bg-amber-100 text-amber-700', info: 'bg-sky-100 text-sky-700' }
let timer
async function load() { try { items.value = await api.notifications(s.profileName) } catch { /* ignore */ } }
onMounted(() => { load(); timer = setInterval(load, 120000) })
onBeforeUnmount(() => clearInterval(timer))
function go(n) { open.value = false; router.push(n.route) }
function onBlur() { setTimeout(() => (open.value = false), 150) }
function toggle() { open.value = !open.value; if (open.value) load() }
</script>

<template>
  <div class="relative">
    <button class="btn-ghost relative p-2" title="Notifications" @click="toggle" @blur="onBlur">
      <Bell class="h-[18px] w-[18px]" />
      <span v-if="items.length" class="absolute -right-0.5 -top-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-rose-600 px-1 text-[10px] font-bold text-white">{{ items.length }}</span>
    </button>
    <div v-if="open" class="absolute right-0 z-40 mt-1 w-80 overflow-hidden rounded-xl bg-white shadow-xl ring-1 ring-slate-200">
      <div class="border-b border-slate-100 px-4 py-2.5 text-sm font-semibold text-slate-900">Notifications</div>
      <div v-if="!items.length" class="flex flex-col items-center gap-1 px-4 py-8 text-sm text-slate-400"><CheckCircle2 class="h-6 w-6 text-emerald-500" /> All caught up</div>
      <button v-for="(n, i) in items" :key="i" class="flex w-full gap-3 border-b border-slate-50 px-4 py-3 text-left hover:bg-slate-50" @mousedown.prevent="go(n)">
        <span class="h-fit rounded-lg p-1.5" :class="TONE[n.type]"><component :is="ICONS[n.icon] || Bell" class="h-4 w-4" /></span>
        <span class="min-w-0"><span class="block text-sm font-medium text-slate-900">{{ n.title }}</span><span class="block truncate text-xs text-slate-500">{{ n.detail }}</span></span>
      </button>
    </div>
  </div>
</template>
