import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  { path: '/', redirect: '/pos' },
  { path: '/pos', name: 'pos', component: () => import('./views/PosView.vue'), meta: { title: 'Billing' } },
  { path: '/invoices', name: 'invoices', component: () => import('./views/InvoicesView.vue'), meta: { title: 'Invoices' } },
  { path: '/shift', name: 'shift', component: () => import('./views/ShiftView.vue'), meta: { title: 'Shift' } },
  { path: '/stock', name: 'stock', component: () => import('./views/StockView.vue'), meta: { title: 'Stock' } },
  { path: '/items', name: 'items', component: () => import('./views/ItemsView.vue'), meta: { title: 'Items', manager: true } },
  { path: '/labels', name: 'labels', component: () => import('./views/LabelsView.vue'), meta: { title: 'Barcode Labels', manager: true } },
  { path: '/import', name: 'import', component: () => import('./views/ImportView.vue'), meta: { title: 'Import Items', manager: true } },
  { path: '/pricing', name: 'pricing', component: () => import('./views/PricingView.vue'), meta: { title: 'Pricing', manager: true } },
  { path: '/purchase', name: 'purchase', component: () => import('./views/PurchaseView.vue'), meta: { title: 'Purchase', manager: true } },
  { path: '/reports', name: 'reports', component: () => import('./views/ReportsView.vue'), meta: { title: 'Reports', manager: true } },
  { path: '/settings', name: 'settings', component: () => import('./views/SettingsView.vue'), meta: { title: 'Settings', manager: true } },
  { path: '/:pathMatch(.*)*', redirect: '/pos' },
]

const router = createRouter({
  history: createWebHistory('/onepos/'),
  routes,
})

export default router
