<script setup>
// Shows the receipt in the design chosen in Settings: built-in, custom HTML or an ERPNext Print Format.
import { ref, watch, computed } from 'vue'
import { api } from '@/api'
import { useSession } from '@/stores/session'
import Receipt from '@/components/Receipt.vue'
import { Loader2, AlertTriangle } from 'lucide-vue-next'

const props = defineProps({ inv: { type: Object, required: true } })
const s = useSession()
const design = computed(() => s.settings.receipt_design || 'builtin')
const html = ref(null)
const loading = ref(false)
const error = ref('')
const frame = ref(null)
const height = ref(420)
const width = ref(310)
const zoom = ref(1)
const box = ref(null)

async function load() {
  html.value = null; error.value = ''
  if (design.value === 'builtin' || !props.inv?.name) return
  loading.value = true
  try {
    const r = await api.renderReceipt(props.inv.name)
    html.value = r.html
  } catch (e) { error.value = e.message || String(e) } finally { loading.value = false }
}
watch(() => [props.inv?.name, design.value], load, { immediate: true })

function onLoad() {
  const f = frame.value
  if (!f) return
  try {
    const doc = f.contentDocument
    // ERPNext's print view has its own Print / PDF buttons: not needed here
    const st = doc.createElement('style')
    st.textContent = '.action-banner, .print-format-gutter > .btn, .print-preview-sidebar { display: none !important; }'
    doc.head.appendChild(st)
    if (design.value === 'print_format') {
      width.value = Math.max(doc.documentElement.scrollWidth, doc.body?.scrollWidth || 0, 300)
      const room = box.value?.parentElement?.clientWidth || width.value
      zoom.value = Math.min(1, room / width.value) // A4 formats are shrunk to fit the window (printing is not affected)
    }
    height.value = Math.min(Math.max(doc.documentElement.scrollHeight, doc.body?.scrollHeight || 0) + 8, 4000)
  } catch { /* ignore */ }
  f.dataset.ready = '1'
}
</script>

<template>
  <Receipt v-if="design === 'builtin' || error" :inv="inv" />
  <div v-if="error" class="mx-auto mt-2 flex max-w-[300px] items-start gap-1.5 rounded-lg bg-amber-50 p-2 text-xs text-amber-800">
    <AlertTriangle class="mt-0.5 h-3.5 w-3.5 shrink-0" /> Custom receipt failed, showing the built-in one: {{ error }}
  </div>
  <div v-else-if="design !== 'builtin'" ref="box" class="force-light mx-auto overflow-hidden bg-white"
    :style="design === 'print_format' ? { width: width * zoom + 'px', height: height * zoom + 'px' } : {}">
    <div v-if="loading" class="flex h-40 w-[300px] items-center justify-center text-slate-400"><Loader2 class="h-5 w-5 animate-spin" /></div>
    <iframe v-else-if="html" id="receipt-frame" ref="frame" :srcdoc="html"
      :style="design === 'print_format' ? { width: width + 'px', height: height + 'px', transform: `scale(${zoom})`, transformOrigin: '0 0' } : { height: height + 'px' }"
      class="block border-0 bg-white" :class="design === 'print_format' ? '' : 'w-[310px]'" title="Receipt" @load="onLoad" />
  </div>
</template>
