<script setup>
import { toasts } from '@/stores/toast'
import { CheckCircle2, AlertTriangle, Info } from 'lucide-vue-next'
</script>

<template>
  <div class="pointer-events-none fixed bottom-4 right-4 z-50 flex w-96 max-w-[calc(100vw-2rem)] flex-col gap-2">
    <TransitionGroup name="toast">
      <div v-for="t in toasts" :key="t.id"
        class="pointer-events-auto flex items-start gap-2 rounded-lg px-4 py-3 text-sm text-white shadow-lg"
        :class="t.type === 'error' ? 'bg-rose-600' : t.type === 'info' ? 'bg-slate-800' : 'bg-emerald-600'">
        <AlertTriangle v-if="t.type === 'error'" class="mt-0.5 h-4 w-4 shrink-0" />
        <Info v-else-if="t.type === 'info'" class="mt-0.5 h-4 w-4 shrink-0" />
        <CheckCircle2 v-else class="mt-0.5 h-4 w-4 shrink-0" />
        <span class="whitespace-pre-line">{{ t.message }}</span>
      </div>
    </TransitionGroup>
  </div>
</template>

<style>
.toast-enter-active, .toast-leave-active { transition: all .2s ease; }
.toast-enter-from, .toast-leave-to { opacity: 0; transform: translateY(8px); }
</style>
