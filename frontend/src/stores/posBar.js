// Billing actions shown in the app header (and in the counter-mode bar).
// PosView fills this while it is on screen; the header just renders it.
import { reactive } from 'vue'

export const posBar = reactive({
  visible: false, // billing screen is on screen and a shift is open
  held: 0,
  canPark: false,
  exchange: false,
  showImages: true,
  shiftInfo: '',
  actions: {},
})
