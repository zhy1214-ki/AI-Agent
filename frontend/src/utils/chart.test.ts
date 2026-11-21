import { describe, expect, it } from 'vitest'
import { buildChartOption } from './chart'
import type { ChartSpec, ChartType, QueryResult } from '../types'

const data: QueryResult = { columns: ['日期', '销售额'], rows: [{ 日期: '第 1 日', 销售额: 10 }, { 日期: '第 2 日', 销售额: 20 }], row_count: 2 }
const spec: ChartSpec = { type: 'line', title: '销售趋势', x_field: '日期', y_fields: ['销售额'] }

describe('schema-only chart conversion', () => {
  it.each<ChartType>(['line', 'bar', 'pie', 'donut'])('renders %s from supplied result values', type => {
    const option = buildChartOption({ ...spec, type }, data)
    expect(option).toMatchObject({ tooltip: { renderMode: 'richText' } })
    if (type === 'pie' || type === 'donut') expect(option).toMatchObject({ series: [{ data: [{ name: '第 1 日', value: 10 }, { name: '第 2 日', value: 20 }] }] })
    else expect(option).toMatchObject({ series: [{ type, data: [10, 20] }] })
  })
  it('rejects columns absent from the real result', () => {
    expect(buildChartOption({ ...spec, y_fields: ['不存在'] }, data)).toEqual({ series: [] })
    expect(buildChartOption({ ...spec, x_field: '不存在' }, data)).toEqual({ series: [] })
  })
  it('does not pass through executable or arbitrary model options', () => {
    const untrusted = { ...spec, tooltip: { formatter: 'alert(document.cookie)' }, customCode: 'eval(secret)' }
    const serialized = JSON.stringify(buildChartOption(untrusted, data))
    expect(serialized).not.toMatch(/alert|eval|secret|document/)
  })
  it('bounds rendering and handles nonfinite numbers safely', () => {
    const rows = Array.from({ length: 300 }, () => ({ 日期: 'a', 销售额: Infinity }))
    const option = buildChartOption(spec, { ...data, rows, row_count: 300 })
    expect(option).toMatchObject({ series: [{ data: Array(200).fill(null) }] })
  })
  it('supports an empty result without fabricated values', () => {
    expect(buildChartOption(spec, { ...data, rows: [], row_count: 0 })).toMatchObject({ series: [{ data: [] }] })
  })
})


it('converts exact decimal strings for charts while keeping missing values as gaps', () => {
  const option = buildChartOption(spec, { ...data, rows: [{ 日期: 'a', 销售额: '12.30' }, { 日期: 'b', 销售额: null }], row_count: 2 })
  expect(option).toMatchObject({ series: [{ data: [12.3, null] }] })
})
