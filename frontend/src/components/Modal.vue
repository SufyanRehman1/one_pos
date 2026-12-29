<script setup>
import { onMounted, onBeforeUnmount } from 'vue'
import { X } from 'lucide-vue-next'

const props = defineProps({
  title: String,
  size: { type: String, default: 'md' }, // sm | md | lg | xl
  closable: { type: Boolean, default: true },
})
const emit = defineEmits(['close'])

const widths = { sm: 'max-w-sm', md: 'max-w-lg', lg: 'max-w-3xl', xl: 'max-w-5xl' }

function onKey(e) {
  if (e.key === 'Escape' && props.closable) emit('close')
}
onMounted(() => window.addEventListener('keydown', onKey))
onBeforeUnmount(() => window.removeEventListener('keydown', onKey))
</script>

<template>
  <Teleport to="body">
    <div class="fixed inset-0 z-40 flex items-start justify-center overflow-y-auto bg-black/50 p-4 sm:items-center"
      @mousedown.self="closable && emit('close')">
      <div class="card my-8 w-full" :class="widths[size]">
        <div class="flex items-center justify-between border-b border-slate-100 px-5 py-3">
          <h3 class="text-base font-semibold text-slate-900">{{ title }}</h3>
          <button v-if="closable" class="btn-ghost -mr-2 p-1.5" @click="emit('close')"><X class="h-5 w-5" /></button>
        </div>
        <div class="p-5"><slot /></div>
        <div v-if="$slots.footer" class="flex justify-end gap-2 border-t border-slate-100 px-5 py-3">
          <slot name="footer" />
        </div>
      </div>
    </div>
  </Teleport>
</template>
