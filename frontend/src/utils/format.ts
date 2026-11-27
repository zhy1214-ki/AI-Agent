import type { Metric } from '../types'

export function formatDate(value: string): string {
  return new Intl.DateTimeFormat('zh-CN', { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value))
}

export function formatMetricValue(metric: Metric): string {
  const match = /^(-?)(\d+)(?:\.(\d+))?$/.exec(String(metric.value).replace(/,/g, '').trim())
  if (!match) return formatCell(metric.value)
  const [, sign, whole = '0', fraction = ''] = match
  const ratio = metric.unit === '%' || /比例|占比|增长率|percent|rate/i.test(metric.label)
  const money = !ratio && (/^(¥|￥|元|人民币元|CNY|RMB)$/i.test(metric.unit) || /金额|销售额|总额|收入|营收|成本|利润|amount|sales|revenue|price/i.test(metric.label))
  const count = !money && !/均值|平均|mean|avg/i.test(metric.label) && /行数|数量|次数|天数|count/i.test(metric.label)
  const places = count ? 0 : 2
  const factor = 10n ** BigInt(places)
  let scaled = BigInt(whole) * factor + BigInt((fraction + '00').slice(0, places) || '0')
  if (Number(fraction[places] || '0') >= 5) scaled += 1n
  const integer = (scaled / factor).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ',')
  const decimals = places ? (scaled % factor).toString().padStart(places, '0') : ''
  const shownDecimals = money ? decimals : decimals.replace(/0+$/, '')
  return `${sign && scaled !== 0n ? '-' : ''}${integer}${shownDecimals ? '.' + shownDecimals : ''}`
}
export function formatCell(value: unknown): string {
  if (value === null || value === undefined) return '—'
  if (typeof value === 'number') return value.toLocaleString('zh-CN', { maximumFractionDigits: 2 })
  return typeof value === 'object' ? JSON.stringify(value) : String(value)
}
