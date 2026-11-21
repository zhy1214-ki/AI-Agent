import { test } from '@playwright/test'
import { mkdir } from 'node:fs/promises'

test('capture the four desktop pages and mobile preview', async ({ page }) => {
  await mkdir('../docs/screenshots', { recursive: true })
  for (const [name, path] of [['home', '/'], ['analysis', '/analysis?example=sales'], ['datasource', '/datasource'], ['history', '/history']]) {
    await page.goto(path!)
    if (name === 'datasource') await page.getByLabel('查看表结构界面示例').check()
    await page.locator('h1').waitFor()
    await page.waitForTimeout(700) // Let ECharts finish its entrance animation before capture.
    await page.screenshot({ path: `../docs/screenshots/${name}.png`, fullPage: true })
  }
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/')
  await page.waitForTimeout(700)
  await page.screenshot({ path: '../docs/screenshots/home-mobile.png', fullPage: true })
})
