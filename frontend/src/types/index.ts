export type ChartType = 'line' | 'bar' | 'pie' | 'donut'
export interface ChartSpec { type: ChartType; title: string; x_field: string; y_fields: string[] }
export interface QueryResult { columns: string[]; rows: Record<string, unknown>[]; row_count: number }
export interface Metric { label: string; value: string | number; unit: string }
export interface AnalysisSection {
  id: string; title: string; generated_sql: string; columns: string[]
  rows: Record<string, unknown>[]; row_count: number; source_row_count: number
  metrics: Metric[]; chart_spec: ChartSpec | null; execution_time_ms: number
  status: 'success' | 'failed'; summary: string; warnings: string[]
  column_types?: Record<string, string>
  statistics?: Record<string, Record<string, string | number | null>>
  error?: { code: string; message: string; stage?: string | null } | null
}
export interface AnalysisReport {
  request_id?: string | null; error?: { code: string; message: string; stage?: string | null } | null
  columns?: string[]; rows?: Record<string, unknown>[]; row_count?: number
  result_sets?: QueryResult[]
  analysis_sections?: AnalysisSection[]; is_complete?: boolean
  planned_queries?: number; completed_queries?: number; current_step?: string; total_execution_time_ms?: number
  agent_steps?: string[]; tool_counts?: Record<string, number>
  analysis_id: string; question: string; generated_sql: string; summary: string; metrics: Metric[]
  chart_config: ChartSpec | null; query_result: QueryResult; execution_time_ms: number; status: string; created_at: string
}
export interface HistoryItem {
  status?: string; is_complete?: boolean
  analysis_id: string; title: string; question: string; summary: string; chart_config: ChartSpec | null
  query_result: QueryResult; created_at: string
}
export interface DatabaseStatus {
  database_type: string; database_name: string; status: 'connected' | 'not_configured' | 'unavailable'
  table_count: number | null; checked_at: string; message: string
}
export interface ColumnInfo { name: string; data_type: string; primary_key: boolean; nullable: boolean; comment: string }
export interface TableInfo { name: string; comment: string; columns: ColumnInfo[] }
export interface SchemaResponse { database_name: string; tables: TableInfo[] }
