<script setup>
// One dashboard route; each role gets its own dashboard.
import { useSession } from '@/stores/session'
import CashierDashboard from '@/components/dash/CashierDashboard.vue'
import ManagerDashboard from '@/components/dash/ManagerDashboard.vue'
import ExecutiveDashboard from '@/components/dash/ExecutiveDashboard.vue'

const s = useSession()
</script>

<template>
  <ManagerDashboard v-if="s.role === 'manager'" />
  <ExecutiveDashboard v-else-if="s.role === 'executive'" />
  <CashierDashboard v-else />
</template>
