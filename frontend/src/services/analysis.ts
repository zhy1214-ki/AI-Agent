import { api } from '../api'
import type { AnalysisReport } from '../types'

const pending = new Map<string, Promise<AnalysisReport>>()

export function analysisLoadingText(reportId: string, requestId: string): string {
  if (reportId) return '正在加载报告'
  return pending.has(requestId) ? '正在提交' : '正在恢复报告'
}

// Called exclusively by a user submit event. Route loading only recovers by GET.
export function startAnalysis(question: string): string {
  const id = crypto.randomUUID()
  const result = api.analyze(question, id)
  pending.set(id, result)
  void result.then(() => pending.delete(id), () => pending.delete(id))
  return id
}

export function recoverAnalysis(id: string): Promise<AnalysisReport> {
  return pending.get(id) || api.request(id)
}
