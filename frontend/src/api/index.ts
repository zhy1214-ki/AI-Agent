import axios from 'axios'
import type { AnalysisReport, DatabaseStatus, HistoryItem, SchemaResponse } from '../types'

const http = axios.create({ baseURL: '/api', timeout: 15000 })
export function errorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    return error.response?.data?.error?.message || (error.code === 'ECONNABORTED' ? '请求超时或结果尚未确认，请查询原请求状态，不要重复提交。' : '无法连接后端服务，请确认 FastAPI 已启动。')
  }
  return '请求未能完成，请稍后重试。'
}
export const api = {
  status: () => http.get<DatabaseStatus>('/database/status').then(r => r.data),
  schema: () => http.get<SchemaResponse>('/database/schema').then(r => r.data),
  history: (search = '') => http.get<{ items: HistoryItem[] }>('/history', { params: { search } }).then(r => r.data.items),
  report: (id: string) => http.get<AnalysisReport>(`/history/${encodeURIComponent(id)}`).then(r => r.data),
  analyze: (question: string, request_id: string) => http.post<AnalysisReport>('/analyze', { question, request_id }, { timeout: 90000 }).then(r => r.data),
  request: (id: string) => http.get<AnalysisReport>('/analysis-requests/' + encodeURIComponent(id)).then(r => r.data),
}
