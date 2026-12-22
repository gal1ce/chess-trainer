import { svelte } from '@sveltejs/vite-plugin-svelte'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [svelte()],
  server: { port: 5173, proxy: { '/api': process.env.API ?? 'http://127.0.0.1:8765' } },
})
