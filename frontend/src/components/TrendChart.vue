<script setup>
// Lightweight SVG column chart (sales) with a profit line. No chart library needed.
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { money, fmtDate } from '@/utils/format'

const props = defineProps({
  series: { type: Array, default: () => [] },
  showProfit: { type: Boolean, default: true },
  profitHint: { type: Boolean, default: true }, // "profit hidden" note when the line is off
})
// drawn at the real width of the box, so text keeps its size on wide screens
const box = ref(null)
const W = ref(760)
const H = 240, PL = 56, PR = 12, PT = 12, PB = 28
let ro
onMounted(() => {
  ro = new ResizeObserver(([e]) => { W.value = Math.max(320, Math.round(e.contentRect.width)) })
  if (box.value) ro.observe(box.value)
})
onBeforeUnmount(() => ro?.disconnect())
const hover = ref(null)

const max = computed(() => {
  const m = Math.max(1, ...props.series.map((d) => Math.max(d.sales, props.showProfit ? d.profit : 0)))
  const p = Math.pow(10, Math.floor(Math.log10(m)))
  return Math.ceil(m / p) * p
})
const min = computed(() => Math.min(0, ...props.series.map((d) => (props.showProfit ? d.profit : 0))))
const span = computed(() => max.value - min.value || 1)
const bw = computed(() => (W.value - PL - PR) / Math.max(1, props.series.length))
const barW = computed(() => Math.min(bw.value * 0.7, 44)) // a single day stays a slim bar
const y = (v) => PT + (H - PT - PB) * (1 - (v - min.value) / span.value)
const ticks = computed(() => [0, 0.25, 0.5, 0.75, 1].map((t) => min.value + span.value * t))
const line = computed(() => props.series.map((d, i) => `${i ? 'L' : 'M'}${PL + bw.value * i + bw.value / 2},${y(d.profit)}`).join(' '))
const labelEvery = computed(() => Math.ceil(props.series.length / 8))
const trim = (n) => String(Number(n.toFixed(1)))
const short = (v) => Math.abs(v) >= 1e6 ? trim(v / 1e6) + 'M' : Math.abs(v) >= 1e3 ? trim(v / 1e3) + 'k' : Math.round(v)
</script>

<template>
  <div ref="box" class="relative">
    <svg :viewBox="`0 0 ${W} ${H}`" :height="H" class="w-full" @mouseleave="hover = null">
      <g v-for="t in ticks" :key="t">
        <line :x1="PL" :x2="W - PR" :y1="y(t)" :y2="y(t)" stroke="var(--color-slate-200)" stroke-width="1" />
        <text :x="PL - 8" :y="y(t) + 4" text-anchor="end" class="fill-slate-400" font-size="11">{{ short(t) }}</text>
      </g>
      <g v-for="(d, i) in series" :key="d.date" @mouseenter="hover = i">
        <rect :x="PL + bw * i" :y="PT" :width="bw" :height="H - PT - PB" fill="transparent" />
        <rect :x="PL + bw * i + (bw - barW) / 2" :y="y(Math.max(d.sales, 0))" :width="barW" :height="Math.max(0, y(0) - y(d.sales))"
          rx="2" :fill="hover === i ? 'var(--color-brand-700)' : 'var(--color-brand-500)'" />
        <text v-if="i % labelEvery === 0" :x="PL + bw * i + bw / 2" :y="H - 8" text-anchor="middle" class="fill-slate-400" font-size="10">{{ d.date.slice(5) }}</text>
      </g>
      <path v-if="showProfit" :d="line" fill="none" stroke="#f59e0b" stroke-width="2" />
    </svg>
    <div v-if="hover !== null" class="pointer-events-none absolute right-2 top-0 rounded-lg bg-slate-900 px-3 py-2 text-xs text-white shadow">
      <div class="font-semibold">{{ fmtDate(series[hover].date) }}</div>
      <div>Sales: {{ money(series[hover].sales) }} ({{ series[hover].invoices }} bills)</div>
      <div v-if="showProfit" class="text-amber-300">Profit: {{ money(series[hover].profit) }}</div>
    </div>
    <div class="mt-1 flex gap-4 text-xs text-slate-500">
      <span class="flex items-center gap-1"><span class="inline-block h-2.5 w-2.5 rounded-sm bg-brand-500" /> Sales</span>
      <span v-if="showProfit" class="flex items-center gap-1"><span class="inline-block h-0.5 w-4 bg-amber-500" /> Gross profit</span>
      <span v-else-if="profitHint" class="text-slate-400">Profit line hidden · use Show cost</span>
    </div>
  </div>
</template>
