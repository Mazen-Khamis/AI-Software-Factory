/// <reference types="vitest/config" />
// One script and one stylesheet for the whole page, and a script of its own for each library that only some screens draw with
// (ADR-0028), loaded when such a screen opens. The public export writes the first one into its page (FR-166) and shows the tables
// instead of the drawings: a page opened from a folder can load no second script.
import {defineConfig} from 'vite'

export default defineConfig({
  build: {modulePreload: false, cssCodeSplit: false, chunkSizeWarningLimit: 900},
  // Some tests open every screen; on a busy machine the five seconds of the default are not enough for them.
  test: {environment: 'happy-dom', include: ['src/**/*.test.{ts,tsx}'], testTimeout: 30_000}
})
