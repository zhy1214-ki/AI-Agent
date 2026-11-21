<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { Sparkles, TrendingUp, Trophy, ChartPie, ShoppingBag, Database, ShieldCheck, Layers3, Plus, BookOpen, ChevronRight } from 'lucide-vue-next'
import { useWorkspace } from '../stores/workspace'
import { api, errorMessage } from '../api'
import { exampleHistory, suggestions } from '../data/examples'
import type { HistoryItem } from '../types'
import QuestionInput from '../components/QuestionInput.vue'
import ReportCard from '../components/ReportCard.vue'
import { startAnalysis } from '../services/analysis'
const workspace = useWorkspace()
const router = useRouter()
const records = ref<HistoryItem[]>([])
const historyError = ref('')
const submitting = ref(false)
const icons = [TrendingUp, Trophy, ChartPie, ShoppingBag]
const shown = computed(() => workspace.preview ? exampleHistory : records.value)
const connected = computed(() => workspace.database?.status === 'connected')
async function loadHistory() {
  if (workspace.preview) return
  historyError.value = ''
  try { records.value = await api.history() }
  catch (error) { historyError.value = errorMessage(error) }
}
watch(() => workspace.preview, loadHistory)
onMounted(loadHistory)
function submit() {
  if (submitting.value || !workspace.question.trim()) return
  submitting.value = true
  const id = startAnalysis(workspace.question.trim())
  void router.push({ path: '/analysis', query: { request_id: id } })
}
</script>

<template>
  <div class="home-page page-width">
    <section class="hero">
      <div class="hero-eyebrow"><Sparkles :size="14" /> 从一个好问题，开始发现 <span>AI POWERED</span></div>
      <h1>AI 数据分析助手<span class="heading-spark">✦</span></h1>
      <p class="hero-description">使用自然语言分析你的业务数据，快速获取洞察、图表与可视化报告。</p>
      <QuestionInput v-model="workspace.question" :loading="submitting" @submit="submit" />
      <div class="input-footnote"><ShieldCheck :size="13" /> 为只读数据分析而设计 <span>·</span> 第三阶段：受控 Agent 分析，需配置数据源与 Qwen</div>
      <div class="suggestion-label">灵感，从这里开始</div>
      <div class="suggestion-grid"><button v-for="(question, index) in suggestions" :key="question" class="suggestion" @click="workspace.question = question"><span :class="`suggestion-icon color-${index}`"><component :is="icons[index]" :size="18" /></span><span>{{ question }}</span><Plus :size="14" class="suggestion-plus" /></button></div>
    </section>

    <section class="recent-section">
      <div class="section-heading"><div><div class="section-kicker">YOUR INSIGHTS</div><h2>让每一次探索，都有迹可循 <span class="count-pill">{{ shown.length }}</span></h2></div><RouterLink to="/history" class="text-button">查看全部报告<ChevronRight :size="16" /></RouterLink></div>
      <div class="section-subline"><span>{{ workspace.preview ? '看看一份清晰的数据报告，应该是什么样子。' : '从历史报告中，继续发现数据的价值。' }}</span><label class="preview-toggle"><input v-model="workspace.preview" type="checkbox" /><span>显示界面示例</span><span class="example-badge" v-if="workspace.preview">示例数据</span></label></div>
      <div class="reports-grid" v-if="shown.length"><ReportCard v-for="report in shown.slice(0, 3)" :key="report.analysis_id" :report="report" :example="workspace.preview" /></div>
      <div v-else class="empty-state card"><BookOpen :size="30" /><h3>还没有分析报告</h3><p>{{ historyError || '完成一次分析后，报告会出现在这里。' }}</p><button class="secondary-button" @click="workspace.preview = true">浏览界面示例</button></div>
    </section>

    <section class="source-strip card"><div class="source-strip-main"><div class="mysql-icon"><Database :size="26" /></div><div><h3>你的数据，探索的起点</h3><p>MySQL <span>·</span> {{ workspace.database?.database_name || 'analyst_demo' }}</p></div></div><div class="source-facts"><span class="connection-tag" :class="{ connected }"><i />{{ workspace.checking ? '正在检测' : connected ? '连接正常' : workspace.database?.status === 'not_configured' ? '待配置' : '未连接' }}</span><span class="source-table-count"><Layers3 :size="15" />{{ connected ? `${workspace.database?.table_count} 张授权表` : '等待连接数据源' }}</span></div><RouterLink to="/datasource" class="secondary-button">管理数据源<ChevronRight :size="15" /></RouterLink></section>
  </div>
</template>
