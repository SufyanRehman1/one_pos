<script setup>
// Printable shift closing (Z) report, 80mm.
import { useSession } from '@/stores/session'
import { money, qty, fmtDate } from '@/utils/format'

defineProps({ z: { type: Object, required: true } })
const s = useSession()
const t = (d) => String(d || '').slice(11, 16)
</script>

<template>
  <div id="receipt-print" class="force-light mx-auto w-[300px] bg-white p-3 font-mono text-[12px] leading-snug text-black">
    <div class="text-center">
      <div class="text-[15px] font-bold">{{ s.profile.company_name }}</div>
      <div class="font-bold">SHIFT CLOSING (Z) REPORT</div>
      <div>{{ z.name }}</div>
    </div>
    <div class="my-2 border-t border-dashed border-black" />
    <div class="flex justify-between"><span>Counter</span><span>{{ z.pos_profile }}</span></div>
    <div class="flex justify-between"><span>Cashier</span><span>{{ z.user_name }}</span></div>
    <div class="flex justify-between"><span>Opened</span><span>{{ fmtDate(z.period_start_date) }} {{ t(z.period_start_date) }}</span></div>
    <div class="flex justify-between"><span>Closed</span><span>{{ fmtDate(z.period_end_date) }} {{ t(z.period_end_date) }}</span></div>
    <div v-if="z.closed_by !== z.user_name" class="flex justify-between"><span>Closed by</span><span>{{ z.closed_by }}</span></div>
    <div class="my-2 border-t border-dashed border-black" />
    <div class="flex justify-between"><span>Sales invoices</span><span>{{ z.invoices }}</span></div>
    <div class="flex justify-between"><span>Returns ({{ z.returns_count }})</span><span>-{{ money(z.returns_amount, false) }}</span></div>
    <div class="flex justify-between"><span>Items qty</span><span>{{ qty(z.total_quantity) }}</span></div>
    <div class="flex justify-between"><span>Net total</span><span>{{ money(z.net_total, false) }}</span></div>
    <div v-for="tx in z.taxes" :key="tx.account_head" class="flex justify-between"><span class="max-w-[65%] truncate">{{ tx.account_head }}</span><span>{{ money(tx.amount, false) }}</span></div>
    <div class="flex justify-between font-bold"><span>GRAND TOTAL</span><span>{{ money(z.grand_total) }}</span></div>
    <div class="my-2 border-t border-dashed border-black" />
    <template v-if="z.expenses?.length">
      <div class="font-bold">EXPENSES (PETTY CASH)</div>
      <div v-for="e in z.expenses" :key="e.name" class="flex justify-between">
        <span class="max-w-[65%] truncate">{{ e.category }}<span v-if="e.remarks"> · {{ e.remarks }}</span></span><span>-{{ money(e.amount, false) }}</span>
      </div>
      <div class="flex justify-between font-bold"><span>Total expenses</span><span>-{{ money(z.expenses.reduce((a, e) => a + e.amount, 0), false) }}</span></div>
      <div class="my-2 border-t border-dashed border-black" />
    </template>
    <table class="w-full">
      <thead><tr class="text-left"><th>Mode</th><th class="text-right">Expected</th><th class="text-right">Counted</th><th class="text-right">Diff</th></tr></thead>
      <tbody>
        <template v-for="p in z.payments" :key="p.mode_of_payment">
          <tr><td colspan="4" class="pt-1 font-bold">{{ p.mode_of_payment }}</td></tr>
          <tr class="text-[11px]">
            <td>open {{ money(p.opening_amount, false) }}</td>
            <td class="text-right">{{ money(p.expected_amount, false) }}</td>
            <td class="text-right">{{ money(p.closing_amount, false) }}</td>
            <td class="text-right font-bold">{{ money(p.difference, false) }}</td>
          </tr>
        </template>
      </tbody>
    </table>
    <div class="my-2 border-t border-dashed border-black" />
    <div v-if="z.remarks" class="mb-2"><b>Remarks:</b> <span v-html="z.remarks" /></div>
    <div class="mt-6 flex justify-between text-[11px]"><span>Cashier sign: ________</span><span>Manager: ________</span></div>
  </div>
</template>
