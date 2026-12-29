<script setup>
import { nextTick, ref, watch } from 'vue'
import { dialog, closeDialog } from '@/stores/dialog'
import { AlertTriangle, HelpCircle } from 'lucide-vue-next'

const input = ref(null)
const okBtn = ref(null)
watch(() => dialog.open, (v) => { if (v) nextTick(() => (dialog.kind === 'prompt' ? input.value?.focus() : okBtn.value?.focus())) })
function ok() { closeDialog(dialog.kind === 'prompt' ? (dialog.value || '').trim() || null : true) }
function cancel() { closeDialog(dialog.kind === 'prompt' ? null : false) }
</script>

<template>
  <Teleport to="body">
    <Transition name="fade">
      <div v-if="dialog.open" class="fixed inset-0 z-[60] flex items-center justify-center bg-black/50 p-4" @mousedown.self="cancel" @keydown.esc="cancel">
        <form class="card w-full max-w-sm p-5" @submit.prevent="ok">
          <div class="flex gap-3">
            <span class="h-fit rounded-full p-2" :class="dialog.danger ? 'bg-rose-100 text-rose-600' : 'bg-brand-100 text-brand-700'">
              <AlertTriangle v-if="dialog.danger" class="h-5 w-5" /><HelpCircle v-else class="h-5 w-5" />
            </span>
            <div class="min-w-0 flex-1">
              <h3 class="font-semibold text-slate-900">{{ dialog.title }}</h3>
              <p v-if="dialog.message" class="mt-1 whitespace-pre-line text-sm text-slate-600">{{ dialog.message }}</p>
              <input v-if="dialog.kind === 'prompt'" ref="input" v-model="dialog.value" class="input mt-3" :placeholder="dialog.placeholder" @keydown.esc.prevent="cancel" />
            </div>
          </div>
          <div class="mt-5 flex justify-end gap-2">
            <button type="button" class="btn-secondary" @click="cancel">Cancel</button>
            <button ref="okBtn" class="min-w-24" :class="dialog.danger ? 'btn-danger' : 'btn-primary'" @keydown.esc.prevent="cancel">{{ dialog.confirmText }}</button>
          </div>
        </form>
      </div>
    </Transition>
  </Teleport>
</template>

<style>
.fade-enter-active, .fade-leave-active { transition: opacity .15s ease; }
.fade-enter-from, .fade-leave-to { opacity: 0; }
</style>
