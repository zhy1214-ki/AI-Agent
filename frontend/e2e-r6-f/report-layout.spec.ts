import { expect, test } from '@playwright/test'
import type { AnalysisReport } from '../src/types'

const rawMean = '9853.4666666666666666666666666666666667'
const reportId = '00000000-0000-4000-8000-000000000601'
const requestId = '00000000-0000-4000-8000-000000000602'
const amounts = [5529, 10561, 14570, 5701, 14840, 10526, 7896, 13238, 7750, 14402, 7297, 9848, 5717, 4347, 7768, 6468, 13236, 3842, 13920, 9527, 9494, 7462, 17085, 10254, 13121, 13314, 5433, 9491, 8604, 14363]
const trend = {
  columns: ['day', 'sales_amount'], row_count: 30,
  rows: amounts.map((value, i) => ({ day: new Date(Date.UTC(2026, 9, 24 + i)).toISOString().slice(0, 10), sales_amount: value.toFixed(2) })),
}
const ranking = {
  columns: ['product_id', 'product_name', 'sales_amount'], row_count: 5,
  rows: [107646, 47481, 44415, 35483, 18705].map((value, i) => ({ product_id: i + 1, product_name: `Mock 商品 ${i + 1}`, sales_amount: value.toFixed(2) })),
}
const report: AnalysisReport = {
  analysis_id: reportId, request_id: requestId, status: 'success', created_at: '2026-01-01T00:00:00Z',
  question: '离线 Mock：请分析固定日期范围的销售情况，首先生成每日销售额趋势，再返回销售额最高的五个商品；这段较长标题用于验证窄屏布局。',
  summary: `Mock 趋势合计295604.00元；均值${rawMean}，只用于界面回归。`,
  generated_sql: 'SELECT day, sales_amount FROM mock_trend', metrics: [], chart_config: null, query_result: trend, execution_time_ms: 0,
  analysis_sections: [
    {
      id: 'query-1', title: '时间趋势', status: 'success', generated_sql: 'SELECT day, sales_amount FROM mock_trend',
      ...trend, source_row_count: 30, execution_time_ms: 0, warnings: [],
      summary: `Mock daily_sales_amount合计295604.00；均值${rawMean}。`,
      metrics: [{ label: '展示行数', value: 30, unit: '' }, { label: 'daily_sales_amount（展示结果合计）', value: '295604.00', unit: '' }, { label: 'daily_sales_amount（展示结果均值）', value: rawMean, unit: '' }, { label: 'daily_sales_amount（展示结果最大值）', value: '17085.00', unit: '' }],
      chart_spec: { type: 'line', title: '时间趋势', x_field: 'day', y_fields: ['sales_amount'] },
    },
    {
      id: 'query-2', title: 'Top5排名', status: 'success', generated_sql: 'SELECT product_id, product_name, sales_amount FROM mock_top5',
      ...ranking, source_row_count: 5, execution_time_ms: 0, warnings: [], summary: 'Mock 商品排名，仅供布局回归。',
      metrics: [{ label: '展示行数', value: 5, unit: '' }, { label: 'sales_amount（展示结果合计）', value: '253730.00', unit: '' }],
      chart_spec: { type: 'bar', title: 'Top5排名', x_field: 'product_name', y_fields: ['sales_amount'] },
    },
  ],
}

test.beforeEach(async ({ page }) => {
  await page.route('**/*', route => {
    if (new URL(route.request().url()).origin !== 'http://127.0.0.1:5184' || route.request().method() !== 'GET') return route.abort('blockedbyclient')
    return route.continue()
  })
  await page.route('**/api/**', async route => {
    const request = route.request(), url = new URL(request.url())
    expect(request.method(), 'UI recovery must not attempt an analysis POST').toBe('GET')
    if (url.pathname === '/api/database/status') return route.fulfill({ json: { status: 'not_configured', database_name: 'analyst_demo', checked_at: report.created_at, message: 'Mock offline status' } })
    if (url.pathname === `/api/history/${reportId}` || url.pathname === `/api/analysis-requests/${requestId}`) return route.fulfill({ json: report })
    return route.abort('blockedbyclient')
  })
})

for (const width of [320, 375, 390, 768, 1024, 1440]) {
  test(`report cards, charts and SQL controls fit ${width}px`, async ({ page }, testInfo) => {
    await page.setViewportSize({ width, height: 1050 })
    const posts: string[] = []
    page.on('request', request => { if (request.method() === 'POST') posts.push(request.url()) })
    await page.goto(`/analysis?id=${reportId}`)
    await expect(page.locator('.analysis-section')).toHaveCount(2)
    await expect(page.locator('.analysis-section canvas')).toHaveCount(2)
    const mean = page.locator('[data-section-id="query-1"] .metric-card').nth(2).locator('strong')
    await expect(mean).toHaveText('9,853.47')
    await expect(mean).toHaveAttribute('title', rawMean)
    const dimensions = await page.evaluate(() => ({ viewport: innerWidth, document: document.documentElement.scrollWidth, overflowX: getComputedStyle(document.body).overflowX }))
    expect(dimensions.document).toBeLessThanOrEqual(width)
    expect(dimensions.overflowX).not.toBe('hidden')
    const cards = await page.locator('.metric-card').evaluateAll(elements => elements.map(card => {
      const value = card.querySelector('.metric-number')!, cardBox = card.getBoundingClientRect(), valueBox = value.getBoundingClientRect()
      return { left: valueBox.left, right: valueBox.right, cardLeft: cardBox.left, cardRight: cardBox.right }
    }))
    for (const card of cards) { expect(card.left).toBeGreaterThanOrEqual(card.cardLeft); expect(card.right).toBeLessThanOrEqual(card.cardRight) }
    for (const canvas of await page.locator('.analysis-section .chart-canvas').all()) {
      const bounds = await canvas.boundingBox()
      expect(bounds).not.toBeNull()
      expect(bounds!.width).toBeGreaterThan(200)
      expect(bounds!.x + bounds!.width).toBeLessThanOrEqual(width)
    }
    for (const section of await page.locator('.analysis-section').all()) {
      const button = section.getByRole('button', { name: '查看区块 SQL', exact: true })
      const bounds = await button.boundingBox()
      expect(bounds).not.toBeNull()
      expect(bounds!.x).toBeGreaterThanOrEqual(0)
      expect(bounds!.x + bounds!.width).toBeLessThanOrEqual(width)
      await button.click()
      const drawer = page.locator('.el-drawer:visible')
      await expect(drawer).toBeVisible()
      const sql = (await section.getAttribute('data-section-id')) === 'query-1' ? report.analysis_sections![0]!.generated_sql : report.analysis_sections![1]!.generated_sql
      await expect(drawer.locator('.sql-code')).toHaveText(sql)
      await drawer.locator('.el-drawer__close-btn').click()
      await expect(drawer).toBeHidden()
    }
    await expect(page.locator('[data-section-id="query-1"] .el-table__body-wrapper tbody tr')).toHaveCount(30)
    await page.reload()
    await expect(mean).toHaveAttribute('title', rawMean)
    expect(posts).toEqual([])
    await page.screenshot({ path: testInfo.outputPath(`report-${width}.png`), fullPage: true })
  })
}

test('legacy single-section examples keep their report and SQL drawer behavior', async ({ page }) => {
  await page.goto('/analysis?example=sales')
  await expect(page.locator('.preview-banner')).toContainText('界面示例')
  await expect(page.locator('.metric-card')).toHaveCount(3)
  await expect(page.locator('.metric-number').first()).toContainText('.00')
  await expect(page.locator('.chart-canvas canvas')).toHaveCount(1)
  await page.getByRole('button', { name: '查看 SQL', exact: true }).click()
  await expect(page.locator('.el-drawer:visible .sql-code')).toContainText('SELECT DATE(created_at)')
  await page.locator('.el-drawer:visible .el-drawer__close-btn').click()
  await expect(page.locator('.el-drawer:visible')).toHaveCount(0)
})

for (const [mode, url, label] of [
  ['history', `/api/history/${reportId}`, '正在加载报告'],
  ['recovery', `/api/analysis-requests/${requestId}`, '正在恢复报告'],
] as const) {
  test(`${mode} GET has the correct loading text and never submits`, async ({ page }) => {
    let release!: () => void
    const gate = new Promise<void>(resolve => { release = resolve })
    await page.route(`**${url}`, async route => { expect(route.request().method()).toBe('GET'); await gate; await route.fulfill({ json: report }) })
    await page.goto(mode === 'history' ? `/analysis?id=${reportId}` : `/analysis?request_id=${requestId}`)
    await expect(page.getByRole('button', { name: label, exact: true })).toBeVisible()
    await expect(page.getByRole('heading', { name: label, exact: true })).toBeVisible()
    await expect(page.getByRole('button', { name: '正在提交', exact: true })).toHaveCount(0)
    release()
    await expect(page.locator('.analysis-section')).toHaveCount(2)
  })
}
