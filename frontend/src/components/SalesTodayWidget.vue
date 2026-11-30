<script setup>
// Manager-only sidebar card: today's sales, change vs yesterday (same time), hourly sparkline.
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import { api } from '@/api'
import { useSession } from '@/stores/session'
import { money } from '@/utils/format'
import { BarChart3, TrendingUp, TrendingDown } from 'lucide-vue-next'

const s = useSession()
const d = ref(null)
let t
async function load() { try { d.value = await api.salesToday(s.profileName) } catch { /* ignore */ } }
onMounted(() => { load(); t = setInterval(load, 120000) })
onBeforeUnmount(() => clearInterval(t))
const path = computed(() => {
  const h = d.value?.hourly || []
  if (h.length < 2) return ''
  const max = Math.max(...h, 1)
  return h.map((v, i) => `${i ? 'L' : 'M'}${(i / (h.length - 1)) * 160},${36 - (v / max) * 32}`).join(' ')
})
</script>

<template>
  <div v-if="d" class="rounded-xl p-3" style="background: #121b2e">
    <div class="flex items-center gap-1.5 text-xs" style="color: #8b97ad"><BarChart3 class="h-3.5 w-3.5" /> Sales today</div>
    <div class="mt-1 flex items-baseline gap-2">
      <span class="text-lg font-bold text-white tabular">{{ money(d.total) }}</span>
      <span v-if="d.change !== null" class="flex items-center gap-0.5 text-xs font-semibold" :class="d.change >= 0 ? 'text-emerald-400' : 'text-rose-400'">
        <TrendingUp v-if="d.change >= 0" class="h-3 w-3" /><TrendingDown v-else class="h-3 w-3" />{{ Math.abs(d.change) }}%
      </span>
    </div>
    <div class="text-[11px]" style="color: #6f7c93">{{ d.invoices }} bills · yesterday {{ money(d.yesterday) }}</div>
    <svg v-if="path" viewBox="0 0 160 38" class="mt-2 h-9 w-full" preserveAspectRatio="none">
      <path :d="path" fill="none" stroke="#34d399" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke" />
    </svg>
  </div>
</template>
