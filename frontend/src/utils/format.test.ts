import { expect, it } from 'vitest'
import { formatMetricValue } from './format'

it.each([
  ['daily_sales_amount（展示结果均值）', '9853.4666666666666666666666666666666667', '', '9,853.47'],
  ['销售总额', '295604', '', '295,604.00'],
  ['余额', '9007199254740993.995', '元', '9,007,199,254,740,994.00'],
  ['成本', '-1.005', '', '-1.01'],
  ['金额', '-0.001', '元', '0.00'],
  ['展示行数', 30, '', '30'],
  ['订单数量', '12000', '', '12,000'],
  ['平均订单数量', '12.345', '', '12.35'],
  ['销售额增长率', '12.3000', '%', '12.3'],
  ['温度', '23.456', '℃', '23.46'],
  ['示例总销售额', '39,900', '¥', '39,900.00'],
  ['说明', '暂无数据', '', '暂无数据'],
])('formats %s for display without changing its original value', (label, value, unit, expected) => {
  const metric = { label, value, unit }
  expect(formatMetricValue(metric)).toBe(expected)
  expect(metric.value).toBe(value)
})
