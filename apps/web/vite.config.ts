import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    host: true,
    proxy: {
      '/api': { target: process.env.STENO_API ?? 'http://localhost:8000', rewrite: (p) => p.replace(/^\/api/, '') },
    },
  },
})
