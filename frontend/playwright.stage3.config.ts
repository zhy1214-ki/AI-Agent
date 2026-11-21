import { defineConfig } from '@playwright/test'
import stage2 from './playwright.stage2.config'
export default defineConfig({
  ...stage2,
  outputDir: '../.cache/stage3-browser-output',
  reporter: [['list'], ['json', { outputFile: '../.cache/stage3-browser.json' }]],
})
