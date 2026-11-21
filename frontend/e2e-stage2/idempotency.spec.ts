import { expect, test } from '@playwright/test'

function result(id: string, question: string, status = 'success') {
  return { analysis_id: 'synthetic-analysis', request_id: id, question, status,
    generated_sql: 'SELECT COUNT(*) AS count FROM orders LIMIT 200',
    summary: '查询完成，共返回 1 行。', metrics: [], chart_config: null,
    query_result: { columns: ['count'], rows: [{ count: 42 }], row_count: 1 },
    execution_time_ms: 3, created_at: '2026-11-21T00:00:00Z', error: null }
}

test('explicit submit once; reload restores by GET without another POST', async ({ page }) => {
  const posts: { request_id: string; question: string }[] = []
  const saved = new Map<string, ReturnType<typeof result>>()
  await page.route('http://127.0.0.1:5174/api/**', async route => {
    const request = route.request(), path = new URL(request.url()).pathname
    if (path === '/api/analyze') {
      const body = request.postDataJSON(); posts.push(body)
      saved.set(body.request_id, result(body.request_id, body.question))
      return route.fulfill({ json: saved.get(body.request_id) })
    }
    if (path.startsWith('/api/analysis-requests/')) return route.fulfill({ json: saved.get(path.split('/').pop()!) })
    return route.fulfill({ json: { status: 'not_configured', items: [], message: 'offline fixture' } })
  })
  await page.goto('/')
  await page.getByRole('textbox', { name: '数据分析问题' }).fill('统计订单数量')
  await page.getByRole('button', { name: '开始分析', exact: true }).click()
  await expect(page.getByText('查询完成，共返回 1 行。')).toBeVisible()
  expect(posts).toHaveLength(1)
  expect(posts[0]!.request_id).toMatch(/^[0-9a-f-]{36}$/)
  await expect(page).toHaveURL(/request_id=/)
  await page.reload()
  await expect(page.getByText('查询完成，共返回 1 行。')).toBeVisible()
  expect(posts).toHaveLength(1)
})

test('opening old question routes only prefills; no billable POST', async ({ page }) => {
  let posts = 0
  await page.route('http://127.0.0.1:5174/api/**', route => {
    if (route.request().method() === 'POST') posts++
    return route.fulfill({ json: { status: 'not_configured', items: [], message: 'offline fixture' } })
  })
  await page.goto('/analysis?question=legacy-question')
  await expect(page.getByRole('textbox', { name: '数据分析问题' })).toHaveValue('legacy-question')
  await page.reload()
  await expect(page.getByRole('textbox', { name: '数据分析问题' })).toHaveValue('legacy-question')
  expect(posts).toBe(0)
})

test('processing and uncertain POST only permit GET status recovery', async ({ page }) => {
  let posts = 0
  const id = 'bf75d1bd-281d-4b52-aeaa-ab028cbb293a'
  let state = result(id, 'pending question', 'processing')
  await page.route('http://127.0.0.1:5174/api/**', route => {
    if (route.request().method() === 'POST') posts++
    if (route.request().url().includes('/analysis-requests/')) return route.fulfill({ json: state })
    return route.fulfill({ json: { status: 'not_configured', items: [] } })
  })
  await page.goto('/analysis?request_id=' + id)
  await expect(page.getByText('原请求仍在处理中。查询状态不会重复调用模型。')).toBeVisible()
  await expect(page.getByRole('textbox', { name: '数据分析问题' })).toBeDisabled()
  await expect(page.locator('.question-box button[type=submit]')).toBeDisabled()
  state = { ...state, status: 'interrupted', error: { code: 'ANALYSIS_INTERRUPTED', message: '执行中断，未自动重跑' } } as typeof state
  await page.getByRole('button', { name: '查询原请求状态' }).click()
  await expect(page.getByText('执行中断，未自动重跑')).toBeVisible()
  expect(posts).toBe(0)
})
