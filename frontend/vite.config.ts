import { fileURLToPath, URL } from 'node:url'
import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

const apiTarget = process.env.VITE_API_TARGET || 'http://localhost:8010'
const apiProxy = { '/api': { target: apiTarget, changeOrigin: true } }
// Narrowly allow Cloudflare Quick Tunnel hostnames; never set allowedHosts=true.
const allowedHosts = ['.trycloudflare.com']

export default defineConfig({
  plugins: [vue()],
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  server: { port: 5185, proxy: apiProxy, allowedHosts },
  // Staging verification only. Production should serve dist with Nginx/Caddy + /api reverse proxy.
  preview: { port: 5185, proxy: apiProxy, allowedHosts },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['src/test-setup.ts'],
    include: ['src/**/*.{test,spec}.ts'],
  },
})
