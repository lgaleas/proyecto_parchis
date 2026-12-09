import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import process from 'node:process';

// El navegador solo habla con Vite; Vite reenvía /api al backend.
// Sin CORS, y la misma URL sirve con .venv (localhost) o con Docker (API_TARGET).
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': {
        target: process.env.API_TARGET ?? 'http://localhost:8000',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
})