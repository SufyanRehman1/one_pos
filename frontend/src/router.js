import { createRouter, createWebHistory } from 'vue-router'

// meta.roles: who may open the screen. sell = cashier + manager,
// view = manager + executive, manager = manager only. meta.feature: a cashier
// may also open it when the manager turned that screen on (Settings → Cashier access).
const SELL = ['cashier', 'manager']
const VIEW = ['manager', 'executive']
const MANAGER = ['manager']

const routes = [
  { path: '/', name: 'home', component: { render: () => null }, meta: { title: '' } }, // replaced by the role's home
  { path: '/dashboard', name: 'dashboard', component: () => import('./views/DashboardView.vue'), meta: { title: 'Dashboard', roles: ['cashier', 'manager', 'executive'] } },
  { path: '/pos', name: 'pos', component: () => import('./views/PosView.vue'), meta: { title: 'Billing', roles: SELL } },
  { path: '/invoices', name: 'invoices', component: () => import('./views/InvoicesView.vue'), meta: { title: 'Invoices', roles: SELL } },
  { path: '/shift', name: 'shift', component: () => import('./views/ShiftView.vue'), meta: { title: 'Shift', roles: SELL } },
  { path: '/stock', name: 'stock', component: () => import('./views/StockView.vue'), meta: { title: 'Stock', roles: MANAGER, feature: 'stock' } },
  { path: '/items', name: 'items', component: () => import('./views/ItemsView.vue'), meta: { title: 'Items', roles: MANAGER, feature: 'items' } },
  { path: '/labels', name: 'labels', component: () => import('./views/LabelsView.vue'), meta: { title: 'Barcode Labels', roles: MANAGER, feature: 'labels' } },
  { path: '/import', name: 'import', component: () => import('./views/ImportView.vue'), meta: { title: 'Import Items', roles: MANAGER } },
  { path: '/pricing', name: 'pricing', component: () => import('./views/PricingView.vue'), meta: { title: 'Pricing', roles: MANAGER, feature: 'pricing' } },
  { path: '/purchase', name: 'purchase', component: () => import('./views/PurchaseView.vue'), meta: { title: 'Purchase', roles: MANAGER, feature: 'purchase' } },
  { path: '/reports', name: 'reports', component: () => import('./views/ReportsView.vue'), meta: { title: 'Reports', roles: VIEW } },
  // Users live in Settings now; the old address still works
  { path: '/users', redirect: { path: '/settings', query: { tab: 'users' } } },
  { path: '/settings', name: 'settings', component: () => import('./views/SettingsView.vue'), meta: { title: 'Settings', roles: MANAGER } },
  { path: '/:pathMatch(.*)*', redirect: '/' },
]

const router = createRouter({
  history: createWebHistory('/onepos/'),
  routes,
})

export default router
