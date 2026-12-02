<script setup>
// Eye button that shows / hides every buying price and cost on the page.
import { ui } from '@/stores/ui'
import { Eye, EyeOff } from 'lucide-vue-next'

defineProps({ label: { type: Boolean, default: false } })
</script>

<template>
  <button type="button" class="cost-eye" :class="label ? 'cost-eye-label' : ''" :title="ui.showCost ? 'Hide buying prices' : 'Show buying prices'"
    @click.stop="ui.showCost = !ui.showCost">
    <component :is="ui.showCost ? EyeOff : Eye" class="h-3.5 w-3.5" />
    <span v-if="label">{{ ui.showCost ? 'Hide cost' : 'Show cost' }}</span>
  </button>
</template>
