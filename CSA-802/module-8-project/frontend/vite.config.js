import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5174,
    proxy: {
      '/api': 'http://127.0.0.1:8018',
      '/ws': { target: 'ws://127.0.0.1:8018', ws: true },
    },
  },
})
