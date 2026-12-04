import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

const apiTarget = process.env.NETPULSE_API_TARGET || 'http://127.0.0.1:8001'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/devices': apiTarget,
      '/analytics': apiTarget,
      '/alerts': apiTarget,
      '/auth': apiTarget,
    },
  },
})
