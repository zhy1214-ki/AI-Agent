import { defineConfig } from '@playwright/test'
export default defineConfig({
  testDir: './e2e-stage2', fullyParallel: false, workers: 1,
  outputDir: '../.cache/stage2-browser-output',
  reporter: [['list'], ['json', { outputFile: '../.cache/stage2-browser.json' }]],
  use: { baseURL: 'http://127.0.0.1:5174', browserName: 'chromium', channel: 'msedge', headless: true },
  webServer: { command: 'npm run dev -- --port 5174', url: 'http://127.0.0.1:5174', reuseExistingServer: false, timeout: 30000 },
})
