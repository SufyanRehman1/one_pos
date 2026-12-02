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
    isManager: false,
    profiles: [],
    profile: null, // details of selected POS Profile
    shift: null, // POS Opening Entry status for the selected profile
  }),
  getters: {
    profileName: (s) => s.profile?.name,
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
        this.isManager = !!b.is_manager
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
      if (!this.profile) return
      try { this.shift = await api.getShift(this.profile.name) } catch { this.shift = null }
    },
    clearProfile() {
      this.profile = null
      this.shift = null
      save(null)
    },
  },
})
