<script setup>
// A buying price / cost / profit figure: hidden as •••• until the eye is clicked.
import { ui } from '@/stores/ui'
import { money } from '@/utils/format'

const props = defineProps({
  value: { type: [Number, String], default: null },
  percent: Boolean, // show as "12.5%"
  zero: Boolean, // show 0 instead of the dash
  empty: { type: String, default: '—' },
})
const isEmpty = () => props.value === null || props.value === undefined || props.value === '' || (!props.percent && !props.zero && !Number(props.value))
</script>

<template>
  <span v-if="isEmpty()" class="text-slate-300">{{ empty }}</span>
  <button v-else-if="!ui.showCost" type="button" class="cost-dots" title="Hidden · click to show" @click.stop="ui.showCost = true">••••</button>
  <span v-else>{{ percent ? `${value}%` : money(value) }}</span>
</template>
