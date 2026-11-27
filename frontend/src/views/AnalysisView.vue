<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElTable, ElTableColumn } from 'element-plus/es/components/table/index'
import { ElAlert } from 'element-plus/es/components/alert/index'
import { Sparkles, Code2, Clock3, FileCheck2, CalendarDays, Table2, ChartNoAxesCombined, Info, House, Search } from 'lucide-vue-next'
import { api, errorMessage } from '../api'
import { exampleReports } from '../data/examples'
import { useWorkspace } from '../stores/workspace'
import type { AnalysisReport } from '../types'
import { formatCell, formatDate, formatMetricValue } from '../utils/format'
import QuestionInput from '../components/QuestionInput.vue'
import ChartView from '../components/ChartView.vue'
import SqlDrawer from '../components/SqlDrawer.vue'
import AnalysisSectionView from '../components/AnalysisSectionView.vue'
import { startAnalysis, recoverAnalysis, analysisLoadingText } from '../services/analysis'
const route = useRoute()
const router = useRouter()
const workspace = useWorkspace()
const report = ref<AnalysisReport | null>(null)
const busy = ref(false)
const processing = ref(false)
const loadingText = ref('正在提交')
const error = ref('')
const sqlOpen = ref(false)
const isExample = computed(() => report.value?.status === 'example')
let requestVersion = 0
async function load() {
  const version = ++requestVersion
  report.value = null; error.value = ''; busy.value = false; processing.value = false; sqlOpen.value = false
  const example = typeof route.query.example === 'string' ? route.query.example : ''
  if (example) {
    report.value = exampleReports.find(item => item.analysis_id === example) || null
    if (!report.value) error.value = '未找到该界面示例。'
    return
  }
  const id = typeof route.query.id === 'string' ? route.query.id : ''
  const question = typeof route.query.question === 'string' ? route.query.question.trim() : ''
  if (question) workspace.question = question
  const requestId = typeof route.query.request_id === 'string' ? route.query.request_id : ''
  if (!id && !requestId) return
  loadingText.value = analysisLoadingText(id, requestId)
  busy.value = true
  try {
    const result = id ? await api.report(id) : await recoverAnalysis(requestId)
    if (version !== requestVersion) return
    if (result.status === 'processing') {
      processing.value = true
      loadingText.value = '正在恢复报告'
      error.value = '原请求仍在处理中。查询状态不会重复调用模型。'
    } else if (result.status === 'partial') {
      report.value = result
    } else if (result.error || result.status === 'failed' || result.status === 'interrupted') {
      error.value = (result.error?.message || '原请求未完成，不会自动重跑。') + (result.error?.stage ? ' · 阶段：' + result.error.stage : '')
    } else report.value = result
  } catch (cause) { if (version === requestVersion) error.value = errorMessage(cause) }
  finally { if (version === requestVersion) busy.value = false }
}
async function submit() {
  if (busy.value || processing.value || !workspace.question.trim()) return
  loadingText.value = '正在提交'
  busy.value = true
  const id = startAnalysis(workspace.question.trim())
  await router.replace({ path: '/analysis', query: { request_id: id } })
}
watch(() => route.fullPath, load, { immediate: true })
</script>

<template>
  <div class="page-width inner-page">
    <div class="breadcrumb"><RouterLink to="/">工作空间</RouterLink><span>/</span><span>分析工作台</span></div>
    <template v-if="report">
      <ElAlert v-if="report.status === 'partial'" title="报告不完整：仅展示已完成区块，失败区块未自动重试。" type="warning" :closable="false" show-icon />
      <div v-if="isExample" class="preview-banner"><Info :size="17" /><span><b>界面示例</b> · 以下数据仅用于展示页面，未调用 AI、未查询数据库、未保存为报告。</span></div>
      <div class="page-heading"><div><div class="section-kicker">ANALYSIS WORKSPACE</div><h1>{{ report.question }}</h1><div class="report-meta"><span><CalendarDays :size="14" />{{ isExample ? '示例日期' : formatDate(report.created_at) }}</span><span :class="{ 'example-text': isExample }"><FileCheck2 :size="14" />{{ isExample ? '预览中 · 未保存' : '已保存的历史报告' }}</span></div></div><div class="heading-actions"><button class="secondary-button" @click="sqlOpen = true"><Code2 :size="16" />查看 SQL</button><RouterLink to="/" class="icon-button" aria-label="返回首页"><House :size="19" /></RouterLink></div></div>
      <section class="insight-card"><div class="insight-icon"><Sparkles :size="22" /></div><div><h2>{{ isExample ? '分析结论示例' : '数据分析结论' }}<span class="small-pill">{{ isExample ? 'UI PREVIEW' : 'DATA INSIGHT' }}</span></h2><p>{{ report.summary }}</p></div></section>
      <template v-if="report.analysis_sections?.length">
        <AnalysisSectionView v-for="section in report.analysis_sections" :key="section.id" :section="section" :report="report" />
      </template>
      <template v-else>
      <section class="metric-grid"><div v-for="metric in report.metrics" :key="metric.label" class="metric-card card"><span>{{ metric.label }}</span><strong :title="String(metric.value)"><small v-if="metric.unit === '¥'">¥</small><span class="metric-number">{{ formatMetricValue(metric) }}</span><small v-if="metric.unit !== '¥'">{{ metric.unit }}</small></strong><div class="metric-note"><span class="metric-dash" />{{ isExample ? '仅为示例统计值' : '基于本次查询结果' }}</div></div></section>
      <section class="card chart-panel"><div class="card-heading"><div><h2>{{ report.chart_config?.title || '数据可视化' }}</h2><p>{{ isExample ? '示例数据 · 人民币元' : '基于历史保存的查询结果' }}</p></div><span class="chart-label"><ChartNoAxesCombined :size="15" />{{ report.chart_config?.type === 'line' ? '趋势分析' : report.chart_config?.type === 'bar' ? '排名分析' : '占比分析' }}</span></div><ChartView v-if="report.chart_config && report.query_result.rows.length" :spec="report.chart_config" :data="report.query_result" /><div v-else class="empty-state"><ChartNoAxesCombined :size="32" /><p>当前结果暂无可用图表</p></div></section>
      <section class="card detail-panel"><div class="card-heading"><div class="inline-heading"><Table2 :size="18" /><h2>数据明细</h2><span class="count-pill">{{ report.query_result.row_count }} 行</span></div><span class="muted">{{ isExample ? '界面示例' : '历史数据快照' }}</span></div><ElTable :data="report.query_result.rows" max-height="420" empty-text="本次查询没有返回数据"><ElTableColumn v-for="column in report.query_result.columns" :key="column" :label="column" :prop="column" min-width="160"><template #default="scope">{{ formatCell(scope.row[column]) }}</template></ElTableColumn></ElTable></section>
      </template>
      <div class="report-bottom-note">{{ isExample ? '示例仅展示界面与交互，不代表实际查询结果。' : '此报告展示保存时的结果，未重新执行查询。' }}</div>
      <SqlDrawer v-model="sqlOpen" :report="report" />
    </template>
    <template v-else>
      <div class="page-heading"><div><div class="section-kicker">ANALYSIS WORKSPACE</div><h1>让问题，变成洞察。</h1><p>从一个业务问题开始，构建你的数据分析报告。</p></div></div>
      <ElAlert v-if="error" :title="error" type="warning" :closable="false" show-icon class="analysis-alert" />
      <QuestionInput v-model="workspace.question" :loading="busy || processing" :loading-text="loadingText" compact @submit="submit" />
      <button v-if="route.query.request_id && !busy" class="secondary-button" @click="load">查询原请求状态</button>
      <div v-if="busy" class="execution-state card" role="status"><span class="spinner purple" /><div><h3>{{ loadingText }}</h3><p>等待后端响应</p></div><Clock3 :size="20" /></div>
      <div v-else class="workspace-placeholder card"><span class="empty-orbit"><Search :size="32" /><Sparkles :size="16" /></span><h2>你的下一份洞察，从这里开始</h2><p>第三阶段支持最多两个受控分析区块；请先配置专用只读账户和 Qwen。</p><div class="preview-links"><RouterLink v-for="item in exampleReports" :key="item.analysis_id" class="secondary-button" :to="{ path: '/analysis', query: { example: item.analysis_id } }">{{ item.chart_config?.title }}示例</RouterLink></div><small>所有示例均明确标注，不会作为真实分析结果保存。</small></div>
    </template>
  </div>
</template>
