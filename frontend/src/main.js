import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from './router'
import { useSession } from './stores/session'
import './style.css'

const app = createApp(App).use(createPinia())
const session = useSession()

// Load the user's roles before the first route resolves, so a screen is never
// mounted for a role that may not use it. "/" and blocked screens go to the
// role's own home (their dashboard).
router.beforeEach((to) => {
  const home = session.home && session.home !== '/' ? session.home : '/pos'
  if (to.name === 'home') return home
  if (!session.canOpen(to.meta)) return to.fullPath === home ? false : home
})

session.init().finally(() => {
  app.use(router).mount('#app')
})
