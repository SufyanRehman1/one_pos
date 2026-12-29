<script setup>
import { ref } from 'vue'
import { api } from '@/api'
import { useSession } from '@/stores/session'
import Modal from './Modal.vue'
import { Loader2, TicketPercent } from 'lucide-vue-next'

const props = defineProps({ customer: String })
const emit = defineEmits(['close', 'apply'])
const s = useSession()
const code = ref('')
const busy = ref(false)
const error = ref('')
async function check() {
  if (!code.value.trim()) return
  busy.value = true; error.value = ''
  try {
    const c = await api.checkCoupon({ profile: s.profileName, code: code.value.trim(), customer: props.customer })
    emit('apply', c)
  } catch (e) { error.value = e.message } finally { busy.value = false }
}
</script>

<template>
  <Modal title="Apply coupon" size="sm" @close="emit('close')">
    <form class="space-y-3" @submit.prevent="check">
      <div class="relative">
        <TicketPercent class="pointer-events-none absolute left-3 top-3 h-5 w-5 text-slate-400" />
        <input v-model="code" class="input h-11 pl-10 font-mono text-base uppercase tracking-wider" placeholder="Coupon code" autofocus />
      </div>
      <p v-if="error" class="rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-700">{{ error }}</p>
      <p class="text-xs text-slate-500">Coupons are ERPNext Coupon Codes (Accounts → Coupon Code) linked to a Pricing Rule.</p>
      <button class="btn-primary h-11 w-full" :disabled="busy || !code.trim()"><Loader2 v-if="busy" class="h-4 w-4 animate-spin" /> Apply</button>
    </form>
  </Modal>
</template>
