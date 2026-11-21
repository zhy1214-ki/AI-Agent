// Explicit UI fixtures. Never returned by the API, persisted, or presented as model output.
import type { AnalysisReport, HistoryItem, SchemaResponse } from '../types'

const series = [3200, 4100, 3500, 4800, 3900, 5200, 4600, 4200, 5800, 5100, 4300, 6100, 5400, 4900, 6600, 5900, 5200, 6300, 7100, 6400, 5600, 7400, 6700, 6100, 7800, 7000, 6500, 8200, 7300, 8600]
const salesRows = series.map((revenue, i) => ({ 日期: `演示第${String(i + 1).padStart(2, '0')}日`, 销售额: revenue }))
const total = series.reduce((sum, value) => sum + value, 0)
export const exampleReports: AnalysisReport[] = [
  {
    analysis_id: 'sales', question: '最近 30 天的销售趋势分析',
    summary: `这是一份界面示例报告。示例数据合计销售额为 ¥${total.toLocaleString('zh-CN')}，第 30 日销售额最高，为 ¥8,600。图表用于展示报告布局，未调用 AI，也未查询数据库。`,
    generated_sql: "-- 界面示例 SQL，未执行\nSELECT DATE(created_at) AS 日期,\n       SUM(total_amount) AS 销售额\nFROM orders\nWHERE status IN ('paid', 'completed')\n  AND created_at >= CURDATE() - INTERVAL 29 DAY\n  AND created_at < CURDATE() + INTERVAL 1 DAY\nGROUP BY DATE(created_at)\nORDER BY 日期\nLIMIT 30;",
    metrics: [{ label: '示例总销售额', value: total.toLocaleString('zh-CN'), unit: '¥' }, { label: '示例日均销售额', value: Math.round(total / 30).toLocaleString('zh-CN'), unit: '¥' }, { label: '示例统计天数', value: 30, unit: '天' }],
    chart_config: { type: 'line', title: '销售额趋势', x_field: '日期', y_fields: ['销售额'] },
    query_result: { columns: ['日期', '销售额'], rows: salesRows, row_count: 30 },
    execution_time_ms: 0, status: 'example', created_at: '2026-01-01T09:30:00Z',
  },
  {
    analysis_id: 'products', question: '销售额最高的五个商品', summary: '界面示例：无线降噪耳机在这组示例数据中销售额最高。排名仅用于预览柱状图与数据表格，未执行真实查询。',
    generated_sql: "-- 界面示例 SQL，未执行\nSELECT p.name AS 商品,\n       SUM(i.quantity * i.unit_price) AS 销售额\nFROM order_items i\nJOIN orders o ON o.id = i.order_id\nJOIN products p ON p.id = i.product_id\nWHERE o.status IN ('paid', 'completed')\nGROUP BY p.id, p.name\nORDER BY 销售额 DESC\nLIMIT 5;",
    metrics: [{ label: '示例上榜商品', value: 5, unit: '款' }, { label: '示例最高销售额', value: '39,900', unit: '¥' }],
    chart_config: { type: 'bar', title: '商品销售额 Top 5', x_field: '商品', y_fields: ['销售额'] },
    query_result: { columns: ['商品', '销售额'], rows: [{ 商品: '无线降噪耳机', 销售额: 39900 }, { 商品: '智能手表', 销售额: 34950 }, { 商品: '轻量跑鞋', 销售额: 26320 }, { 商品: '便携音箱', 销售额: 20720 }, { 商品: '保温杯', 销售额: 13350 }], row_count: 5 },
    execution_time_ms: 0, status: 'example', created_at: '2026-01-01T09:20:00Z',
  },
  {
    analysis_id: 'categories', question: '不同商品类别的销售占比', summary: '界面示例：数码电子占示例销售额的 46%，家居生活占 28%，运动户外占 18%，食品饮料占 8%。这组数据仅用于演示环形图。',
    generated_sql: "-- 界面示例 SQL，未执行\nSELECT c.name AS 类别,\n       SUM(i.quantity * i.unit_price) AS 销售额\nFROM order_items i\nJOIN orders o ON o.id = i.order_id\nJOIN products p ON p.id = i.product_id\nJOIN categories c ON c.id = p.category_id\nWHERE o.status IN ('paid', 'completed')\nGROUP BY c.id, c.name\nLIMIT 20;",
    metrics: [{ label: '示例商品类别', value: 4, unit: '类' }, { label: '示例合计销售额', value: '100,000', unit: '¥' }],
    chart_config: { type: 'donut', title: '品类销售分布', x_field: '类别', y_fields: ['销售额'] },
    query_result: { columns: ['类别', '销售额'], rows: [{ 类别: '数码电子', 销售额: 46000 }, { 类别: '家居生活', 销售额: 28000 }, { 类别: '运动户外', 销售额: 18000 }, { 类别: '食品饮料', 销售额: 8000 }], row_count: 4 },
    execution_time_ms: 0, status: 'example', created_at: '2026-01-01T09:10:00Z',
  },
]

export const exampleHistory: HistoryItem[] = exampleReports.map(report => ({ ...report, title: report.question }))
export const suggestions = ['最近 30 天的销售趋势如何？', '哪个商品的销售额最高？', '分析不同商品类别的销售占比。', '最近一个月的订单数量变化情况。']

const column = (name: string, data_type: string, comment: string, primary_key = false) => ({ name, data_type, comment, primary_key, nullable: false })
export const exampleSchema: SchemaResponse = {
  database_name: 'analyst_demo',
  tables: [
    { name: 'products', comment: '商品目录', columns: [column('id', 'INT', '商品编号', true), column('name', 'VARCHAR(120)', '商品名称'), column('category_id', 'INT', '关联 categories.id'), column('price', 'DECIMAL(12,2)', '商品单价'), column('created_at', 'DATETIME', '上架时间')] },
    { name: 'orders', comment: '订单信息', columns: [column('id', 'INT', '订单编号', true), column('customer_id', 'INT', '关联 customers.id'), column('total_amount', 'DECIMAL(12,2)', '订单金额'), column('status', 'VARCHAR(20)', '订单状态'), column('created_at', 'DATETIME', '下单时间')] },
    { name: 'order_items', comment: '订单明细', columns: [column('id', 'INT', '明细编号', true), column('order_id', 'INT', '关联 orders.id'), column('product_id', 'INT', '关联 products.id'), column('quantity', 'INT', '购买数量'), column('unit_price', 'DECIMAL(12,2)', '成交单价')] },
    { name: 'customers', comment: '客户信息', columns: [column('id', 'INT', '客户编号', true), column('name', 'VARCHAR(100)', '模拟客户名称'), column('created_at', 'DATETIME', '注册时间')] },
    { name: 'categories', comment: '商品分类', columns: [column('id', 'INT', '分类编号', true), column('name', 'VARCHAR(80)', '分类名称')] },
  ],
}
