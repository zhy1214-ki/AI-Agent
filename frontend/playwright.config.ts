import { defineConfig } from '@playwright/test'
export default defineConfig({
  testDir: './e2e', fullyParallel: false, workers: 1,
  use: { baseURL: 'http://127.0.0.1:5174', browserName: 'chromium', channel: 'msedge', headless: true, viewport: { width: 1440, height: 1050 } },
  reporter: 'list',
  webServer: [
    { command: '..\\.venv-r1\\Scripts\\python.exe -m uvicorn app.main:app --app-dir ../backend --host 127.0.0.1 --port 8002', url: 'http://127.0.0.1:8002/api/health', reuseExistingServer: !process.env.CI, timeout: 30000 },
    { command: 'npm run dev', url: 'http://127.0.0.1:5174', reuseExistingServer: !process.env.CI, timeout: 30000 },
  ],
})
