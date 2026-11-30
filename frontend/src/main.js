import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from './router'
import { useSession } from './stores/session'
import './style.css'

const app = createApp(App).use(createPinia())
const session = useSession()

// Load the user's roles before the first route resolves, so manager-only
// screens are never mounted for a cashier.
router.beforeEach((to) => {
  if (to.meta.manager && !session.isManager) return '/pos'
})

session.init().finally(() => {
  app.use(router).mount('#app')
})
