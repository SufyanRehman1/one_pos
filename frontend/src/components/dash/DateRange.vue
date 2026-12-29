<script setup>
// Date filter: quick presets + from / to.
import { computed } from 'vue'
import { today, daysAgo, iso } from '@/utils/format'

const from = defineModel('from')
const to = defineModel('to')
const presets = [
  { key: 'today', label: 'Today', f: () => [today(), today()] },
  { key: '7', label: '7 days', f: () => [daysAgo(6), today()] },
  { key: '30', label: '30 days', f: () => [daysAgo(29), today()] },
  { key: 'month', label: 'This month', f: () => { const n = new Date(); return [iso(new Date(n.getFullYear(), n.getMonth(), 1)), today()] } },
  { key: 'year', label: 'This year', f: () => [iso(new Date(new Date().getFullYear(), 0, 1)), today()] },
]
const active = computed(() => presets.find((p) => { const [a, b] = p.f(); return a === from.value && b === to.value })?.key)
function pick(p) { [from.value, to.value] = p.f() }
</script>

<template>
  <div class="flex flex-wrap items-center gap-2">
    <div class="seg">
      <button v-for="p in presets" :key="p.key" type="button" :class="active === p.key && 'seg-on'" @click="pick(p)">{{ p.label }}</button>
    </div>
    <div class="flex items-center gap-1.5">
      <input v-model="from" type="date" class="input h-9 w-[9.5rem] py-1" :max="to" aria-label="From date" />
      <span class="text-slate-400">–</span>
      <input v-model="to" type="date" class="input h-9 w-[9.5rem] py-1" :min="from" aria-label="To date" />
    </div>
  </div>
</template>
