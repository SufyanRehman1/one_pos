<script setup>
// Dashboard section: title row with optional actions, then content (or a loading / empty state).
import { Loader2, Inbox } from 'lucide-vue-next'

defineProps({
  title: String,
  sub: String,
  loading: Boolean,
  empty: Boolean,
  emptyText: { type: String, default: 'Nothing here yet' },
  emptyIcon: { type: [Object, Function], default: () => Inbox }, // factory: icons are functions
  flush: Boolean, // no padding (tables / lists)
})
</script>

<template>
  <section class="card flex min-w-0 flex-col">
    <header class="flex items-center justify-between gap-3 px-5 pb-2 pt-4">
      <div class="min-w-0">
        <h3 class="truncate text-[15px] font-semibold text-slate-900">{{ title }}</h3>
        <p v-if="sub" class="truncate text-xs text-slate-500">{{ sub }}</p>
      </div>
      <div class="flex shrink-0 items-center gap-1"><slot name="actions" /></div>
    </header>
    <div v-if="loading" class="flex flex-1 items-center justify-center p-8 text-sm text-slate-400"><Loader2 class="mr-2 h-4 w-4 animate-spin" />Loading…</div>
    <div v-else-if="empty" class="flex flex-1 flex-col items-center justify-center gap-2 p-8 text-center text-sm text-slate-400">
      <component :is="emptyIcon" class="h-7 w-7 text-slate-300" />{{ emptyText }}
    </div>
    <div v-else class="flex-1" :class="flush ? 'pb-2' : 'px-5 pb-5'"><slot /></div>
  </section>
</template>
