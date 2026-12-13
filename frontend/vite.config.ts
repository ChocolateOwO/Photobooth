import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'
import { bundledHelp } from './vite.help.ts'

// Build-time instance identity for pairing and health checks.
const instance = process.env.PHOTOBOOTH_INSTANCE ??
  (process.env.VITEST || process.env.NODE_ENV === 'test' ? 'sandbox' : 'main')
const kioskPort = Number(process.env.PHOTOBOOTH_KIOSK_PORT ?? '8111')
const kioskTarget = `http://127.0.0.1:${kioskPort}`

// Keep the browser's Host header (127.0.0.1:<vite port>): the backend allowlist checks the name.
const proxy = {
  '/api': { target: kioskTarget, changeOrigin: false },
  '/kiosk': { target: kioskTarget, changeOrigin: false },
}

export default defineConfig({
  plugins: [bundledHelp(), react()],
  define: {
    __PHOTOBOOTH_INSTANCE__: JSON.stringify(instance),
  },
  server: { host: '127.0.0.1', strictPort: true, proxy },
  preview: { host: '127.0.0.1', strictPort: true, proxy },
  build: { outDir: 'dist', sourcemap: false },
})
