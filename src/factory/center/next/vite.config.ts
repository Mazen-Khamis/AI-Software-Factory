/// <reference types="vitest/config" />
// One JS file and one CSS file under dist/assets, with relative paths, so that the same dist is served at / and inlined
// as a classic script by the public export (FR-166): no code splitting, no module preload, no dynamic import.
import {defineConfig} from 'vite'

export default defineConfig({
  build: {modulePreload: false, cssCodeSplit: false, rollupOptions: {output: {manualChunks: undefined, inlineDynamicImports: true}}},
  test: {environment: 'happy-dom', include: ['src/**/*.test.{ts,tsx}']}
})
