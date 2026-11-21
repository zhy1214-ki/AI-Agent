import { expect, test } from '@playwright/test'

test('home, suggestions and real unavailable AI response', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'AI 数据分析助手' })).toBeVisible()
  await expect(page.getByText('V0.1 · 第一阶段')).toBeVisible()
  await page.getByRole('button', { name: '最近 30 天的销售趋势如何？' }).click()
  await expect(page.getByRole('textbox', { name: '数据分析问题' })).toHaveValue('最近 30 天的销售趋势如何？')
  const response = page.waitForResponse(r => r.url().endsWith('/api/analyze'))
  await page.getByRole('textbox', { name: '数据分析问题' }).press('Enter')
  expect((await response).status()).toBe(501)
  await expect(page.getByText(/第一阶段已完成界面与工程基础/)).toBeVisible()
  await expect(page.locator('.metric-card')).toHaveCount(0)
})

test('Enter shift newline and explicit report examples', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', error => errors.push(error.message))
  await page.goto('/')
  const input = page.getByRole('textbox', { name: '数据分析问题' })
  await input.fill('第一行')
  await input.press('Shift+Enter')
  await input.pressSequentially('second line')
  await expect(input).toHaveValue('第一行\nsecond line')
  await page.locator('.report-card').first().click()
  await expect(page.locator('.preview-banner')).toContainText('未调用 AI')
  await expect(page.locator('.metric-card')).toHaveCount(3)
  await expect(page.locator('.chart-canvas canvas')).toHaveCount(1)
  await page.getByRole('button', { name: '查看 SQL' }).click()
  await expect(page.getByRole('dialog', { name: 'SQL 详情' })).toBeVisible()
  await expect(page.locator('.sql-code')).toContainText('SELECT DATE(created_at)')
  await expect(page.locator('.sql-info')).toContainText('未执行（示例）')
  expect(errors).toEqual([])
})

test('history search, empty state and saved-data mode', async ({ page }) => {
  await page.goto('/history')
  await expect(page.locator('.report-card')).toHaveCount(3)
  const search = page.getByRole('textbox', { name: '搜索报告标题' })
  await search.fill('五个商品')
  await expect(page.locator('.report-card')).toHaveCount(1)
  await page.locator('.report-card').click()
  await expect(page.locator('.metric-card')).toHaveCount(2)
  await page.goto('/history')
  await page.getByRole('textbox', { name: '搜索报告标题' }).fill('不存在的报告')
  await expect(page.getByText('没有找到相关报告')).toBeVisible()
  await page.locator('.empty-state').getByRole('button', { name: '清空搜索' }).click()
  await page.getByLabel('显示界面示例').uncheck()
  await expect(page.locator('.report-card')).toHaveCount(0)
  await expect(page.getByText(/尚未配置数据库凭证/)).toBeVisible()
})

test('datasource shows real status and explicitly selected schema preview', async ({ page }) => {
  await page.goto('/datasource')
  await expect(page.getByText('待配置', { exact: true })).toBeVisible()
  await expect(page.locator('.table-card')).toHaveCount(0)
  await page.getByRole('button', { name: '浏览示例结构' }).click()
  await expect(page.getByText('示例结构 · 并非数据库读取结果')).toBeVisible()
  await expect(page.locator('.table-card')).toHaveCount(5)
  await page.getByRole('textbox', { name: '搜索数据表' }).fill('products')
  await expect(page.locator('.table-card')).toHaveCount(1)
  await page.locator('.table-card').click()
  await expect(page.getByRole('dialog', { name: 'products · 表结构示例' })).toBeVisible()
  await expect(page.getByText('category_id', { exact: true })).toBeVisible()
})

test('mobile navigation and layouts do not overflow', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  for (const path of ['/', '/analysis?example=sales', '/datasource', '/history']) {
    await page.goto(path)
    await expect(page.locator('h1')).toBeVisible()
    const size = await page.evaluate(() => ({ width: window.innerWidth, scroll: document.documentElement.scrollWidth, outside: Array.from(document.querySelectorAll('body *')).filter(el => el.getBoundingClientRect().right > window.innerWidth + 1).map(el => el.className).slice(0, 10) }))
    expect(size.scroll, `${path}: ${JSON.stringify(size)}`).toBeLessThanOrEqual(size.width)
  }
  await page.getByRole('button', { name: '切换导航' }).click()
  await page.getByRole('navigation', { name: '移动端导航' }).getByRole('link', { name: '数据源', exact: true }).click()
  await expect(page).toHaveURL(/\/datasource$/)
})

test('unknown pages have a usable return path', async ({ page }) => {
  await page.goto('/missing-page')
  await page.getByRole('link', { name: '返回首页' }).click()
  await expect(page).toHaveURL('/')
})
