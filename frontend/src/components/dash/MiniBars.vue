<script setup>
// Small column chart (e.g. sales per hour). rows: [{ label, value }]
import { computed } from 'vue'

const props = defineProps({ rows: { type: Array, default: () => [] }, format: { type: Function, default: (v) => v } })
const max = computed(() => Math.max(1, ...props.rows.map((r) => Number(r.value) || 0)))
</script>

<template>
  <div class="flex h-36 items-end gap-1.5">
    <div v-for="(r, i) in rows" :key="i" class="group relative flex h-full flex-1 flex-col justify-end">
      <div class="mx-auto w-full max-w-11 rounded-t-md bg-brand-500/85 transition-all duration-500 group-hover:bg-brand-600" :style="{ height: `${Math.max(3, (Number(r.value) || 0) / max * 100)}%` }" />
      <span class="mt-1 text-center text-[10px] text-slate-400">{{ r.label }}</span>
      <span class="pointer-events-none absolute -top-7 left-1/2 z-10 -translate-x-1/2 whitespace-nowrap rounded-md bg-slate-900 px-2 py-0.5 text-[11px] text-white opacity-0 shadow transition group-hover:opacity-100">{{ format(r.value) }}</span>
    </div>
  </div>
</template>
