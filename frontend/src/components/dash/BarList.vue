<script setup>
// Ranked list with a bar per row (top products, payment modes, counters...).
import { computed } from 'vue'

const props = defineProps({
  rows: { type: Array, default: () => [] }, // [{ label, value, sub? }]
  format: { type: Function, default: (v) => v },
  color: { type: String, default: 'bg-brand-500' },
})
const max = computed(() => Math.max(1, ...props.rows.map((r) => Math.abs(Number(r.value) || 0))))
</script>

<template>
  <ul class="space-y-3">
    <li v-for="(r, i) in rows" :key="i">
      <div class="mb-1 flex items-baseline justify-between gap-3 text-sm">
        <span class="min-w-0 truncate text-slate-700">{{ r.label }}<span v-if="r.sub" class="ml-1.5 text-xs text-slate-400">{{ r.sub }}</span></span>
        <span class="tabular shrink-0 font-medium text-slate-900">{{ format(r.value) }}</span>
      </div>
      <div class="h-1.5 overflow-hidden rounded-full bg-slate-100">
        <div class="h-full rounded-full transition-all duration-500" :class="color" :style="{ width: `${Math.max(2, Math.abs(Number(r.value) || 0) / max * 100)}%` }" />
      </div>
    </li>
  </ul>
</template>
