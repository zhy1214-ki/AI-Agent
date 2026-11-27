import { beforeEach, expect, it, vi } from 'vitest'
import { api } from '../api'
import type { AnalysisReport } from '../types'

vi.mock('../api', () => ({ api: { analyze: vi.fn(), request: vi.fn() } }))
beforeEach(() => { vi.resetModules(); vi.clearAllMocks() })

it('only explicit submission creates a request ID and POST', async () => {
  vi.mocked(api.analyze).mockResolvedValue({ status: 'success' } as AnalysisReport)
  const { startAnalysis } = await import('./analysis')
  const one = startAnalysis('sales')
  const two = startAnalysis('sales')
  expect(one).not.toBe(two)
  expect(api.analyze).toHaveBeenNthCalledWith(1, 'sales', one)
  expect(api.analyze).toHaveBeenNthCalledWith(2, 'sales', two)
})

it('page recovery without an in-memory intent only GETs', async () => {
  vi.mocked(api.request).mockResolvedValue({ status: 'processing' } as AnalysisReport)
  const { recoverAnalysis } = await import('./analysis')
  await recoverAnalysis('existing-id')
  expect(api.request).toHaveBeenCalledWith('existing-id')
  expect(api.analyze).not.toHaveBeenCalled()
})

it('concurrent page recovery shares the one already submitted POST', async () => {
  let finish!: (value: AnalysisReport) => void
  vi.mocked(api.analyze).mockReturnValue(new Promise(resolve => { finish = resolve }))
  const { startAnalysis, recoverAnalysis } = await import('./analysis')
  const id = startAnalysis('sales')
  const one = recoverAnalysis(id), two = recoverAnalysis(id)
  expect(one).toBe(two)
  finish({ status: 'success' } as AnalysisReport)
  await Promise.all([one, two])
  expect(api.analyze).toHaveBeenCalledTimes(1)
  expect(api.request).not.toHaveBeenCalled()
})

it('a failed POST is not automatically resubmitted', async () => {
  vi.mocked(api.analyze).mockRejectedValue(new Error('offline timeout'))
  vi.mocked(api.request).mockResolvedValue({ status: 'interrupted' } as AnalysisReport)
  const { startAnalysis, recoverAnalysis } = await import('./analysis')
  const id = startAnalysis('sales')
  await Promise.resolve()
  await recoverAnalysis(id)
  expect(api.analyze).toHaveBeenCalledTimes(1)
  expect(api.request).toHaveBeenCalledTimes(1)
})

it('history and existing-request loading labels have no submission side effects', async () => {
  const { analysisLoadingText } = await import('./analysis')
  expect(analysisLoadingText('report-id', '')).toBe('正在加载报告')
  expect(analysisLoadingText('', 'existing-id')).toBe('正在恢复报告')
  expect(api.analyze).not.toHaveBeenCalled()
  expect(api.request).not.toHaveBeenCalled()
})

it('labels a pending explicit submission separately from a later recovery', async () => {
  let finish!: (value: AnalysisReport) => void
  vi.mocked(api.analyze).mockReturnValue(new Promise(resolve => { finish = resolve }))
  const { startAnalysis, analysisLoadingText } = await import('./analysis')
  const id = startAnalysis('offline fixture')
  expect(analysisLoadingText('', id)).toBe('正在提交')
  finish({ status: 'success' } as AnalysisReport)
  await Promise.resolve()
  expect(analysisLoadingText('', id)).toBe('正在恢复报告')
  expect(api.analyze).toHaveBeenCalledTimes(1)
  expect(api.request).not.toHaveBeenCalled()
})
