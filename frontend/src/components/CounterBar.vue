<script setup>
// Slim top bar shown in full-screen counter mode (sidebar and header hidden).
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useSession } from '@/stores/session'
import { ui, cycleTheme, exitCounterMode } from '@/stores/ui'
import PosActions from '@/components/PosActions.vue'
import { posBar } from '@/stores/posBar'
import { Minimize2, Sun, Moon, Monitor, Volume2, VolumeX, Store, Clock } from 'lucide-vue-next'

const s = useSession()
const now = ref(new Date())
let t
onMounted(() => { t = setInterval(() => (now.value = new Date()), 1000 * 20) })
onBeforeUnmount(() => clearInterval(t))
const time = computed(() => now.value.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }))
const themeIcon = computed(() => (ui.theme === 'dark' ? Moon : ui.theme === 'system' ? Monitor : Sun))
</script>

<template>
  <div class="flex h-12 shrink-0 items-center justify-between gap-3 border-b border-slate-200 bg-white px-3">
    <div class="flex min-w-0 items-center gap-2.5">
      <span class="flex h-6 w-6 items-center justify-center rounded-md bg-brand-600 text-[11px] font-bold text-white">{{ (s.profile.company_name || "O").slice(0, 1) }}</span>
      <span class="truncate text-sm font-semibold text-slate-900">{{ s.profile.company_name }}</span>
      <span class="hidden items-center gap-1 text-xs text-slate-500 sm:flex"><Store class="h-3.5 w-3.5" /> {{ s.profile.name }}</span>
    </div>
    <PosActions v-if="posBar.visible" class="counter-acts" />
    <div class="flex items-center gap-1">
      <span class="mr-2 hidden items-center gap-1.5 text-sm text-slate-600 md:flex">
        <span class="flex h-6 w-6 items-center justify-center rounded-full bg-brand-100 text-xs font-semibold text-brand-800">{{ (s.fullName || '?').slice(0, 1) }}</span>
        {{ s.fullName }}
      </span>
      <span class="mr-2 flex items-center gap-1 text-sm font-semibold tabular text-slate-700"><Clock class="h-4 w-4 text-slate-400" />{{ time }}</span>
      <button class="btn-ghost p-1.5" :title="ui.sound ? 'Scan sound on' : 'Scan sound off'" @click="ui.sound = !ui.sound">
        <Volume2 v-if="ui.sound" class="h-4 w-4" /><VolumeX v-else class="h-4 w-4" />
      </button>
      <button class="btn-ghost p-1.5" title="Theme" @click="cycleTheme"><component :is="themeIcon" class="h-4 w-4" /></button>
      <button class="btn-secondary ml-1 py-1" title="Exit counter mode (Esc)" @click="exitCounterMode"><Minimize2 class="h-4 w-4" /> <span class="hidden sm:inline">Exit</span></button>
    </div>
  </div>
</template>
