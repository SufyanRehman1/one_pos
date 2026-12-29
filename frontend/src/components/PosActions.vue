<script setup>
// Park / Resume / Exchange / Return / Expense / Reprint, shown in the header on the billing screen.
import { useRouter } from 'vue-router'
import { posBar } from '@/stores/posBar'
import { useSession } from '@/stores/session'
import {
  PauseCircle, PlayCircle, ArrowLeftRight, Undo2, Wallet, Printer,
} from 'lucide-vue-next'

const router = useRouter()
const s = useSession()
</script>

<template>
  <div class="flex items-center gap-1.5">
    <button class="hdr-act" :disabled="!posBar.canPark" title="Park this bill (F6)" @click="posBar.actions.park?.()">
      <PauseCircle class="h-[18px] w-[18px] text-amber-500" /><span class="act-label">Park</span>
    </button>
    <button class="hdr-act relative" title="Resume a parked bill (F7)" @click="posBar.actions.resume?.()">
      <PlayCircle class="h-[18px] w-[18px] text-sky-500" /><span class="act-label">Resume</span>
      <span v-if="posBar.held" class="absolute -right-1.5 -top-1.5 flex h-[18px] min-w-[18px] items-center justify-center rounded-full bg-amber-500 px-1 text-[10px] font-bold text-white ring-2 ring-white">{{ posBar.held }}</span>
    </button>
    <button v-if="s.access.return" class="hdr-act" :class="posBar.exchange ? 'ring-2 ring-violet-500' : ''" title="Exchange items" @click="posBar.actions.exchange?.()">
      <ArrowLeftRight class="h-[18px] w-[18px] text-violet-500" /><span class="act-label">Exchange</span>
    </button>
    <button v-if="s.access.return" class="hdr-act" title="Return items" @click="posBar.actions.ret?.()">
      <Undo2 class="h-[18px] w-[18px] text-rose-500" /><span class="act-label">Return</span>
    </button>
    <span class="mx-0.5 h-6 w-px bg-slate-200" />
    <button v-if="s.access.expense" class="hdr-act" title="Add shift expense (petty cash)" @click="posBar.actions.expense?.()">
      <Wallet class="h-[18px] w-[18px] text-emerald-600" /><span class="act-label">Expense</span>
    </button>
    <button class="hdr-act" title="Reprint a bill" @click="router.push('/invoices')">
      <Printer class="h-[18px] w-[18px] text-slate-500" /><span class="act-label">Reprint</span>
    </button>
  </div>
</template>
