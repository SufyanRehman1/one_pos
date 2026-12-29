<script setup>
// Pick or take a photo; resized in the browser (max 800px) before upload.
import { ref } from 'vue'
import { ImagePlus, Camera, X, Package } from 'lucide-vue-next'
import { toast } from '@/stores/toast'

const props = defineProps({ src: String }) // current image url or object url
const emit = defineEmits(['pick', 'remove'])
const fileInput = ref(null)
const camInput = ref(null)

async function resize(file, max = 800) {
  const url = URL.createObjectURL(file)
  try {
    const img = await new Promise((resolve, reject) => {
      const i = new Image()
      i.onload = () => resolve(i)
      i.onerror = reject
      i.src = url
    })
    const scale = Math.min(1, max / Math.max(img.width, img.height))
    const canvas = document.createElement('canvas')
    canvas.width = Math.round(img.width * scale)
    canvas.height = Math.round(img.height * scale)
    const ctx = canvas.getContext('2d')
    ctx.fillStyle = '#fff'
    ctx.fillRect(0, 0, canvas.width, canvas.height)
    ctx.drawImage(img, 0, 0, canvas.width, canvas.height)
    const blob = await new Promise((r) => canvas.toBlob(r, 'image/jpeg', 0.85))
    return new File([blob], (file.name || 'photo').replace(/\.[^.]+$/, '') + '.jpg', { type: 'image/jpeg' })
  } finally { URL.revokeObjectURL(url) }
}

async function onFile(e) {
  const f = e.target.files?.[0]
  e.target.value = ''
  if (!f) return
  if (!f.type.startsWith('image/')) return toast('Please choose an image file', 'error')
  try {
    const small = await resize(f)
    emit('pick', { file: small, preview: URL.createObjectURL(small) })
  } catch { toast('Could not read this image', 'error') }
}
</script>

<template>
  <div class="flex items-center gap-3">
    <div class="force-light relative flex h-24 w-24 shrink-0 items-center justify-center overflow-hidden rounded-xl bg-white ring-1 ring-slate-200">
      <img v-if="src" :src="src" class="h-full w-full object-contain" alt="" />
      <Package v-else class="h-8 w-8 text-slate-300" />
      <button v-if="src" type="button" class="absolute right-1 top-1 rounded-full bg-white/90 p-0.5 text-rose-600 shadow" title="Remove picture" @click="emit('remove')">
        <X class="h-3.5 w-3.5" />
      </button>
    </div>
    <div class="flex flex-col gap-2">
      <button type="button" class="btn-secondary py-1.5" @click="fileInput.click()"><ImagePlus class="h-4 w-4" /> {{ src ? 'Change picture' : 'Upload picture' }}</button>
      <button type="button" class="btn-secondary py-1.5 sm:hidden" @click="camInput.click()"><Camera class="h-4 w-4" /> Take photo</button>
      <span class="text-[11px] text-slate-400">JPG / PNG / WebP · resized to 800px</span>
    </div>
    <input ref="fileInput" type="file" accept="image/*" class="hidden" @change="onFile" />
    <input ref="camInput" type="file" accept="image/*" capture="environment" class="hidden" @change="onFile" />
  </div>
</template>
