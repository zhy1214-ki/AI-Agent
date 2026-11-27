import { createSSRApp } from 'vue'
import { renderToString } from '@vue/server-renderer'
import { expect, it } from 'vitest'
import QuestionInput from './QuestionInput.vue'

it.each(['正在提交', '正在加载报告', '正在恢复报告'])('shows the supplied loading action: %s', async loadingText => {
  const html = await renderToString(createSSRApp(QuestionInput, { modelValue: '', loading: true, loadingText }))
  expect(html).toContain(loadingText)
  expect(html).toMatch(/<button[^>]*disabled/)
  if (loadingText !== '正在提交') expect(html).not.toContain('正在提交')
})

it('keeps the existing submit label as the default', async () => {
  const html = await renderToString(createSSRApp(QuestionInput, { modelValue: 'fixture question', loading: true }))
  expect(html).toContain('正在提交')
})
