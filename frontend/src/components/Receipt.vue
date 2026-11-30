<script setup>
// 80mm thermal receipt. Rendered inside #receipt-print so window.print() prints only this.
import { useSession } from '@/stores/session'
import { money, qty, fmtDate } from '@/utils/format'

defineProps({ inv: { type: Object, required: true } })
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
      <div v-if="cfg.receipt_show_address !== 0 && s.profile.company_address">{{ s.profile.company_address }}</div>
      <div v-if="cfg.receipt_phone">Ph: {{ cfg.receipt_phone }}</div>
      <div v-if="cfg.receipt_show_tax_id !== 0 && s.profile.tax_id">NTN: {{ s.profile.tax_id }}</div>
      <div class="mt-1 font-bold">{{ inv.is_return ? 'RETURN / CREDIT NOTE' : 'SALES RECEIPT' }}</div>
    </div>
    <div class="my-2 border-t border-dashed border-black" />
    <div class="flex justify-between"><span>Invoice</span><span>{{ inv.name }}</span></div>
    <div class="flex justify-between"><span>Date</span><span>{{ fmtDate(inv.posting_date) }} {{ String(inv.posting_time || '').slice(0, 5) }}</span></div>
    <div class="flex justify-between"><span>Customer</span><span class="max-w-[60%] truncate text-right">{{ inv.customer_name }}</span></div>
    <div class="flex justify-between"><span>Cashier</span><span>{{ inv.cashier }}</span></div>
    <div class="my-2 border-t border-dashed border-black" />
    <table class="w-full">
      <thead><tr class="text-left"><th class="font-bold">Item</th><th class="text-right font-bold">Qty</th><th class="text-right font-bold">Amount</th></tr></thead>
      <tbody>
        <template v-for="(d, i) in inv.items" :key="i">
          <tr><td colspan="3" class="pt-1">{{ d.item_name }}</td></tr>
          <tr>
            <td class="text-[11px]">@ {{ money(d.rate, false) }}<span v-if="d.discount_percentage"> (-{{ d.discount_percentage }}%)</span></td>
            <td class="text-right">{{ qty(d.qty) }}</td>
            <td class="text-right">{{ money(d.amount, false) }}</td>
          </tr>
        </template>
      </tbody>
    </table>
    <div class="my-2 border-t border-dashed border-black" />
    <div class="flex justify-between"><span>{{ inv.discount_amount ? 'Subtotal' : 'Net Total' }}</span><span>{{ money(inv.discount_amount && inv.total ? inv.total : inv.net_total, false) }}</span></div>
    <div v-for="t in inv.taxes" :key="t.description" class="flex justify-between"><span>{{ t.description }}</span><span>{{ money(t.amount, false) }}</span></div>
    <div v-if="inv.coupon_code" class="flex justify-between"><span>Coupon</span><span>{{ inv.coupon_code }}</span></div>
    <div v-if="inv.discount_amount" class="flex justify-between"><span>Discount</span><span>-{{ money(inv.discount_amount, false) }}</span></div>
    <div v-if="inv.rounding_adjustment" class="flex justify-between"><span>Rounding</span><span>{{ money(inv.rounding_adjustment, false) }}</span></div>
    <div class="mt-1 flex justify-between text-[15px] font-bold"><span>TOTAL</span><span>{{ money(inv.payable) }}</span></div>
    <div class="my-2 border-t border-dashed border-black" />
    <div v-for="p in inv.payments" :key="p.mode_of_payment" class="flex justify-between"><span>{{ p.mode_of_payment }}</span><span>{{ money(p.amount, false) }}</span></div>
    <div v-if="inv.change_amount" class="flex justify-between font-bold"><span>Change</span><span>{{ money(inv.change_amount, false) }}</span></div>
    <div v-if="inv.outstanding_amount > 0" class="flex justify-between font-bold"><span>Balance due</span><span>{{ money(inv.outstanding_amount, false) }}</span></div>
    <div class="my-2 border-t border-dashed border-black" />
    <div class="whitespace-pre-line text-center">{{ cfg.receipt_footer || 'Thank you for shopping with us!' }}</div>
  </div>
</template>
