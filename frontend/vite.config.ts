import path from 'node:path'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, type ProxyOptions } from 'vite'

const PYODIDE_VERSION = '314.0.8'

const proxy: Record<string, ProxyOptions> = {
  '/ws': { target: 'ws://127.0.0.1:8000', ws: true },
  // Serve Pyodide from this origin: some browsers block cross-origin importScripts in workers.
  '/pyodide/': {
    target: 'https://cdn.jsdelivr.net',
    changeOrigin: true,
    rewrite: (p) => p.replace(/^\/pyodide\//, `/pyodide/v${PYODIDE_VERSION}/full/`),
  },
}

// Vite 7 (esbuild + Rollup): Vite 8's native Rolldown binding is blocked by Windows Smart App Control.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: { '@': path.resolve(__dirname, './src') },
  },
  server: { proxy },
  preview: { proxy },
})
