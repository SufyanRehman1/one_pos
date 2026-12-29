<script setup>
// One number on a dashboard: icon, label, value, a small line under it and an optional trend.
import { computed } from 'vue'
import { TrendingUp, TrendingDown } from 'lucide-vue-next'

const props = defineProps({
  label: String,
  value: [String, Number],
  sub: String,
  icon: [Object, Function],
  tone: { type: String, default: 'brand' }, // brand | emerald | amber | rose | violet | sky | slate
  trend: { type: Number, default: null }, // percent vs previous period
  to: String, // optional link
  alert: Boolean, // highlight (e.g. something needs attention)
})
const tones = {
  brand: 'bg-brand-50 text-brand-600', emerald: 'bg-emerald-50 text-emerald-600', amber: 'bg-amber-50 text-amber-600',
  rose: 'bg-rose-50 text-rose-600', violet: 'bg-violet-50 text-violet-600', sky: 'bg-sky-50 text-sky-600', slate: 'bg-slate-100 text-slate-500',
}
const up = computed(() => props.trend !== null && props.trend >= 0)
</script>

<template>
  <component :is="to ? 'RouterLink' : 'div'" :to="to" class="kpi" :class="[alert && 'kpi-alert', to && 'kpi-link']">
    <div class="flex items-start justify-between gap-2">
      <span class="kpi-icon" :class="tones[tone]"><component :is="icon" class="h-[18px] w-[18px]" /></span>
      <span v-if="trend !== null" class="kpi-trend" :class="up ? 'text-emerald-600 bg-emerald-50' : 'text-rose-600 bg-rose-50'">
        <component :is="up ? TrendingUp : TrendingDown" class="h-3 w-3" />{{ Math.abs(trend) }}%
      </span>
    </div>
    <div class="mt-3 text-[13px] text-slate-500">{{ label }}</div>
    <div class="kpi-value tabular"><slot>{{ value }}</slot></div>
    <div v-if="sub" class="mt-0.5 truncate text-xs text-slate-400">{{ sub }}</div>
  </component>
</template>
