<script setup>
// One printed slip for an exchange: items returned, items taken, and the difference.
import { useSession } from '@/stores/session'
import { money, qty, fmtDate } from '@/utils/format'

defineProps({ x: { type: Object, required: true } })
const s = useSession()
const cfg = s.settings
</script>

<template>
  <div id="receipt-print" class="force-light mx-auto bg-white p-3 font-mono leading-snug text-black"
    :class="cfg.paper_width === '58mm' ? 'w-[220px] text-[10.5px]' : 'w-[300px] text-[12px]'">
    <div class="text-center">
      <img v-if="cfg.receipt_logo" :src="cfg.receipt_logo" class="mx-auto mb-1 max-h-16 max-w-[70%] object-contain" alt="" />
      <div class="text-[15px] font-bold">{{ s.profile.company_name }}</div>
      <div v-if="cfg.receipt_header" class="whitespace-pre-line">{{ cfg.receipt_header }}</div>
      <div v-if="cfg.receipt_phone">Ph: {{ cfg.receipt_phone }}</div>
      <div class="mt-1 font-bold">EXCHANGE</div>
    </div>
    <div class="my-2 border-t border-dashed border-black" />
    <div class="flex justify-between"><span>Date</span><span>{{ fmtDate(x.sale.posting_date) }} {{ String(x.sale.posting_time || '').slice(0, 5) }}</span></div>
    <div class="flex justify-between"><span>Customer</span><span class="max-w-[60%] truncate text-right">{{ x.sale.customer_name }}</span></div>
    <div class="flex justify-between"><span>Original bill</span><span>{{ x.return.return_against }}</span></div>
    <div class="flex justify-between"><span>Cashier</span><span>{{ x.sale.cashier }}</span></div>
    <div class="my-2 border-t border-dashed border-black" />
    <div class="font-bold">RETURNED · {{ x.return.name }}</div>
    <div v-for="(d, i) in x.return.items" :key="'r' + i" class="flex justify-between gap-2">
      <span class="truncate">{{ d.item_name }} × {{ qty(Math.abs(d.qty)) }}</span><span>-{{ money(Math.abs(d.amount), false) }}</span>
    </div>
    <div class="flex justify-between font-bold"><span>Return value</span><span>-{{ money(x.return_value, false) }}</span></div>
    <div class="my-2 border-t border-dashed border-black" />
    <div class="font-bold">NEW ITEMS · {{ x.sale.name }}</div>
    <div v-for="(d, i) in x.sale.items" :key="'s' + i" class="flex justify-between gap-2">
      <span class="truncate">{{ d.item_name }} × {{ qty(d.qty) }}</span><span>{{ money(d.amount, false) }}</span>
    </div>
    <div v-if="x.sale.discount_amount" class="flex justify-between"><span>Discount</span><span>-{{ money(x.sale.discount_amount, false) }}</span></div>
    <div class="flex justify-between font-bold"><span>New total</span><span>{{ money(x.sale.payable, false) }}</span></div>
    <div class="my-2 border-t border-dashed border-black" />
    <div v-if="x.reduced_balance > 0.005" class="flex justify-between"><span>Reduced old balance</span><span>-{{ money(x.reduced_balance, false) }}</span></div>
    <div class="flex justify-between text-[14px] font-bold">
      <span>{{ x.net >= 0 ? 'CUSTOMER PAID' : 'GIVEN BACK' }}</span><span>{{ money(Math.abs(x.net)) }}</span>
    </div>
    <div v-if="x.sale.outstanding_amount > 0" class="flex justify-between font-bold"><span>Balance due</span><span>{{ money(x.sale.outstanding_amount, false) }}</span></div>
    <div class="my-2 border-t border-dashed border-black" />
    <div class="whitespace-pre-line text-center">{{ cfg.receipt_footer || 'Thank you for shopping with us!' }}</div>
  </div>
</template>
