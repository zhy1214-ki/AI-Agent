import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './e2e-r6-f', workers: 1, fullyParallel: false,
  outputDir: '../.cache/r6-f-browser-output',
  reporter: [['list'], ['json', { outputFile: '../.cache/r6-f-browser.json' }]],
  use: { baseURL: 'http://127.0.0.1:5184', browserName: 'chromium', channel: 'msedge', headless: true, locale: 'zh-CN' },
  // The separately authorized static server must already be running; never auto-start services.
})
