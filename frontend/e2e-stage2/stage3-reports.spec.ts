import { expect, test } from '@playwright/test'

function section(id: string, title: string, type: 'line' | 'bar', columns: string[], rows: Record<string, unknown>[]) {
  return { id, title, generated_sql: 'SELECT safe_columns FROM orders LIMIT 200',
    columns, rows, row_count: rows.length, source_row_count: rows.length,
    metrics: [{ label: '展示行数', value: rows.length, unit: '' }],
    chart_spec: { type, title, x_field: columns[0]!, y_fields: [columns[1]!] },
    execution_time_ms: 2, status: 'success', summary: '基于实际返回数据。', warnings: [], error: null }
}

function report() {
  const one = section('query-1', '时间趋势', 'line', ['day', 'sales'], [{ day: '2026-11-19', sales: '10.10' }, { day: '2026-11-20', sales: '20.20' }])
  const two = section('query-2', 'Top5排名', 'bar', ['product', 'sales'], [{ product: 'Product A', sales: '30.30' }, { product: 'Product B', sales: '10.10' }])
  return { analysis_id: 'analysis-fixture', request_id: 'existing-request', question: '趋势与Top5',
    generated_sql: one.generated_sql, summary: '报告基于SQL返回的数据。', metrics: one.metrics,
    chart_config: one.chart_spec, query_result: { columns: one.columns, rows: one.rows, row_count: one.rows.length },
    execution_time_ms: 4, status: 'success', created_at: '2026-11-21T00:00:00Z', error: null as null | { code: string; message: string; stage: string },
    is_complete: true, planned_queries: 2, completed_queries: 2,
    analysis_sections: [one, two] }
}

async function mocks(page: import('@playwright/test').Page, value: unknown) {
  const counts = { post: 0 }
  await page.route('http://127.0.0.1:5174/api/**', route => {
    if (route.request().method() === 'POST') counts.post++
    if (route.request().url().includes('/analysis-requests/')) return route.fulfill({ json: value })
    return route.fulfill({ json: { status: 'not_configured', items: [] } })
  })
  return counts
}

test('two result sections render charts, tables and section SQL; refresh is GET only', async ({ page }) => {
  const counts = await mocks(page, report())
  await page.goto('/analysis?request_id=existing-request')
  await expect(page.locator('.analysis-section')).toHaveCount(2)
  await expect(page.locator('.chart-canvas canvas')).toHaveCount(2)
  await expect(page.getByRole('heading', { name: '时间趋势', level: 2, exact: true })).toBeVisible()
  const ranking = page.locator('[data-section-id="query-2"]')
  await expect(ranking.getByText('Product A', { exact: true })).toBeVisible()
  await ranking.getByRole('button', { name: '查看区块 SQL' }).click()
  await expect(page.getByRole('dialog', { name: 'SQL 详情' })).toBeVisible()
  await page.reload()
  await expect(page.locator('.analysis-section')).toHaveCount(2)
  expect(counts.post).toBe(0)
})

test('partial report preserves successful block and exposes failed stage', async ({ page }) => {
  const value = report()
  value.status = 'partial'; value.is_complete = false; value.completed_queries = 1
  value.error = { code: 'QUERY_TIMEOUT', message: '查询超时', stage: 'execute_query' }
  value.analysis_sections[1] = { ...value.analysis_sections[1]!, status: 'failed', columns: [], rows: [], row_count: 0,
    chart_spec: null as never, error: value.error as never }
  const counts = await mocks(page, value)
  await page.goto('/analysis?request_id=existing-request')
  await expect(page.getByText('报告不完整：仅展示已完成区块，失败区块未自动重试。')).toBeVisible()
  await expect(page.locator('[data-section-id="query-1"] .chart-canvas canvas')).toHaveCount(1)
  await expect(page.locator('[data-section-id="query-2"]')).toContainText('execute_query')
  await expect(page.locator('[data-section-id="query-2"] .chart-canvas')).toHaveCount(0)
  expect(counts.post).toBe(0)
})

test('empty result degrades to a truthful empty table', async ({ page }) => {
  const value = report()
  value.analysis_sections = [{ ...value.analysis_sections[0]!, rows: [], row_count: 0, metrics: [],
    chart_spec: null as never, warnings: ['空结果不代表业务值为零。'] }]
  value.planned_queries = value.completed_queries = 1
  await mocks(page, value)
  await page.goto('/analysis?request_id=existing-request')
  await expect(page.locator('.analysis-section')).toHaveCount(1)
  await expect(page.locator('.chart-canvas')).toHaveCount(0)
  await expect(page.getByText('本次查询没有返回数据', { exact: true })).toBeVisible()
  await expect(page.getByText('空结果不代表业务值为零。')).toBeVisible()
})
