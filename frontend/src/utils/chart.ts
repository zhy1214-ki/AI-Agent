import type { EChartsCoreOption } from 'echarts/core'
import type { ChartSpec, QueryResult } from '../types'

const colors = ['#7567ee', '#66a4fb', '#63c9b0', '#ffc66c']
export function buildChartOption(spec: ChartSpec, data: QueryResult, mini = false): EChartsCoreOption {
  // Only known schema fields become ECharts options. No model-generated code, HTML or formatter.
  if (!['line', 'bar', 'pie', 'donut'].includes(spec.type) || !data.columns.includes(spec.x_field) || !spec.y_fields.length || new Set(spec.y_fields).size !== spec.y_fields.length || spec.y_fields.includes(spec.x_field) || spec.y_fields.some(field => !data.columns.includes(field))) return { series: [] }
  const rows = data.rows.slice(0, 200)
  const numeric = (value: unknown): number | null => {
    if (typeof value !== 'number' && !(typeof value === 'string' && /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/.test(value))) return null
    const number = Number(value)
    return Number.isFinite(number) && Math.abs(number) <= 1e15 ? number : null
  }
  if (spec.type === 'pie' || spec.type === 'donut') return {
    color: colors, tooltip: { show: !mini, trigger: 'item', renderMode: 'richText' },
    legend: { show: !mini, bottom: 0, icon: 'circle', textStyle: { color: '#78839a', fontSize: 13 } },
    series: [{ type: 'pie', radius: spec.type === 'donut' ? ['52%', '74%'] : '73%', center: ['50%', mini ? '50%' : '44%'], label: { show: !mini, color: '#78839a', formatter: '{d}%' }, itemStyle: { borderColor: '#fff', borderWidth: 4, borderRadius: 6 }, data: rows.map(row => ({ name: String(row[spec.x_field] ?? ''), value: numeric(row[spec.y_fields[0]!]) })) }],
  }
  return {
    color: colors, animationDuration: 500,
    tooltip: { show: !mini, trigger: 'axis', renderMode: 'richText' },
    grid: { left: mini ? 0 : 55, right: mini ? 0 : 22, top: mini ? 12 : 20, bottom: mini ? 0 : 42 },
    xAxis: { type: 'category', show: !mini, boundaryGap: spec.type === 'bar', data: rows.map(row => String(row[spec.x_field] ?? '')), axisLine: { lineStyle: { color: '#e7eaf3' } }, axisTick: { show: false }, axisLabel: { color: '#8b94a9', fontSize: 12, hideOverlap: true } },
    yAxis: { type: 'value', show: !mini, splitLine: { lineStyle: { color: '#eff1f7', type: 'dashed' } }, axisLabel: { color: '#8b94a9', fontSize: 12 } },
    series: spec.y_fields.slice(0, 4).map(field => ({ name: field, type: spec.type === 'bar' ? 'bar' : 'line', data: rows.map(row => numeric(row[field])), smooth: .3, showSymbol: false, barMaxWidth: mini ? 22 : 44, itemStyle: { borderRadius: spec.type === 'bar' ? [5, 5, 0, 0] : 0 }, lineStyle: { width: mini ? 2.5 : 3 }, areaStyle: spec.type === 'line' ? { color: { type: 'linear', x: 0, y: 0, x2: 0, y2: 1, colorStops: [{ offset: 0, color: '#a79df655' }, { offset: 1, color: '#a79df600' }] } } : undefined })),
  }
}
