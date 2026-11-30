import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import tailwindcss from '@tailwindcss/vite'
import path from 'node:path'

// Dev: run `bench start` on :8000, then `npm run dev` here and open http://localhost:8080/onepos
const FRAPPE = process.env.FRAPPE_URL || 'http://127.0.0.1:8000'

export default defineConfig(({ command }) => ({
  plugins: [vue({ template: { transformAssetUrls: { includeAbsolute: false } } }), tailwindcss()],
  base: command === 'build' ? '/assets/one_pos/frontend/' : '/',
  resolve: { alias: { '@': path.resolve(import.meta.dirname, 'src') } },
  build: {
    outDir: '../one_pos/public/frontend',
    emptyOutDir: true,
    target: 'es2020',
    chunkSizeWarningLimit: 800,
  },
  server: {
    port: 8080,
    proxy: {
      '^/(api|assets|files|private|login|app|socket.io)': { target: FRAPPE, changeOrigin: false, ws: true },
    },
  },
}))
