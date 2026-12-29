import { defineStore } from 'pinia'
import { api } from '@/api'

const KEY = 'one_pos_profile'

function readSaved() {
  try { return localStorage.getItem(KEY) } catch { return null }
}
function save(v) {
  try { v ? localStorage.setItem(KEY, v) : localStorage.removeItem(KEY) } catch { /* ignore */ }
}

export const useSession = defineStore('session', {
  state: () => ({
    ready: false,
    error: '',
    user: '',
    fullName: '',
    role: '', // cashier | manager | executive
    isManager: false,
    isAdmin: false,
    canSell: false,
    canViewReports: false,
    deskAccess: false,
    home: '/pos',
    brand: {},
    features: [], // extra screens (items, stock, purchase, pricing, labels)
    seeCost: false,
    access: {}, // returns, discounts, expenses... (see users.py / user_access)
    profiles: [],
    profile: null, // details of selected POS Profile
    shift: null, // POS Opening Entry status for the selected profile
  }),
  getters: {
    profileName: (s) => s.profile?.name,
    isExecutive: (s) => s.role === 'executive',
    // may this user open a screen? meta: { roles: [...], feature?: 'items' | 'stock' | ... }
    canOpen: (s) => (meta = {}) => !meta.roles || meta.roles.includes(s.role) || (s.role === 'cashier' && !!meta.feature && s.features.includes(meta.feature)),
    roleLabel: (s) => ({ manager: s.isAdmin ? 'Administrator' : 'Manager', cashier: 'Cashier', executive: 'Executive' })[s.role] || '',
    settings: (s) => s.profile?.settings || {},
    // can the current user bill right now?
    canBill: (s) => !!(s.shift && s.shift.open && s.shift.is_mine && !s.shift.outdated && !s.shift.settings_error),
  },
  actions: {
    async init() {
      try {
        const b = await api.boot()
        this.user = b.user
        this.fullName = b.full_name
        this.role = b.role || ''
        this.isManager = !!b.is_manager
        this.isAdmin = !!b.is_admin
        this.canSell = !!b.can_sell
        this.canViewReports = !!b.can_view_reports
        this.deskAccess = !!b.desk_access
        // a System Manager's login home is the desk; inside One POS they start on the dashboard
        this.home = (b.home || '').startsWith('/onepos/') ? b.home.slice(7) : this.role === 'cashier' ? '/pos' : '/dashboard'
        this.brand = b.brand || {}
        this.features = b.features || []
        this.seeCost = !!b.see_cost
        this.access = b.access || {}
        this.profiles = b.profiles || []
        const saved = readSaved()
        const pick = this.profiles.includes(saved) ? saved : this.profiles.length === 1 ? this.profiles[0] : null
        if (pick) await this.selectProfile(pick)
      } catch (e) {
        this.error = e.message
      } finally {
        this.ready = true
      }
    },
    async selectProfile(name) {
      this.profile = await api.profile(name)
      save(name)
      await this.refreshShift()
    },
    async reloadProfile() {
      if (this.profile) this.profile = await api.profile(this.profile.name)
    },
    async refreshShift() {
      if (!this.profile || !this.canSell) return
      try { this.shift = await api.getShift(this.profile.name) } catch { this.shift = null }
    },
    clearProfile() {
      this.profile = null
      this.shift = null
      save(null)
    },
  },
})
