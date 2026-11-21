<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { Search, Grid2X2, BookOpen, RefreshCw, Info } from 'lucide-vue-next'
import { useWorkspace } from '../stores/workspace'
import { api, errorMessage } from '../api'
import { exampleHistory } from '../data/examples'
import type { HistoryItem } from '../types'
import ReportCard from '../components/ReportCard.vue'
const workspace = useWorkspace()
const records = ref<HistoryItem[]>([])
const search = ref('')
const error = ref('')
const loading = ref(false)
const items = computed(() => (workspace.preview ? exampleHistory : records.value).filter(item => item.title.toLowerCase().includes(search.value.trim().toLowerCase())).sort((a, b) => b.created_at.localeCompare(a.created_at)))
async function load() {
  if (workspace.preview) return
  loading.value = true; error.value = ''; records.value = []
  try { records.value = await api.history() }
  catch (cause) { error.value = errorMessage(cause) }
  finally { loading.value = false }
}
watch(() => workspace.preview, load)
onMounted(load)
</script>
<template>
  <div class="page-width inner-page history-page">
    <div class="breadcrumb"><RouterLink to="/">工作空间</RouterLink><span>/</span><span>历史报告</span></div>
    <div class="page-heading"><div><div class="section-kicker">YOUR INSIGHT LIBRARY</div><h1>每一份洞察，都值得留下。</h1><p>回顾数据中的发现，继续下一次探索。</p></div><RouterLink to="/analysis" class="primary-button"><Search :size="16" />发起新分析</RouterLink></div>
    <div class="history-toolbar"><div class="history-tab"><Grid2X2 :size="17" />{{ workspace.preview ? '报告界面示例' : '全部报告' }}<span class="count-pill">{{ items.length }}</span></div><div class="history-tools"><label class="search-field"><Search :size="17" /><input v-model="search" placeholder="搜索报告标题…" aria-label="搜索报告标题" /><button v-if="search" class="clear-search" aria-label="清空搜索" @click="search = ''">×</button></label><span class="sort-label">创建时间倒序</span></div></div>
    <div class="history-mode"><label class="preview-toggle"><input v-model="workspace.preview" type="checkbox" />显示界面示例</label><span v-if="workspace.preview"><Info :size="14" />示例未连接数据库，不是已保存的分析报告。</span><button v-else class="text-button" :disabled="loading" @click="load"><RefreshCw :size="14" />刷新报告</button></div>
    <div v-if="loading" class="empty-state card" role="status"><span class="spinner purple" /><p>正在读取历史报告</p></div>
    <div v-else-if="items.length" class="reports-grid"><ReportCard v-for="item in items" :key="item.analysis_id" :report="item" :example="workspace.preview" /></div>
    <div v-else class="empty-state card"><BookOpen :size="36" /><h3>{{ search ? '没有找到相关报告' : '你的洞察画廊，等待第一份报告' }}</h3><p>{{ error || (search ? '试试其他关键词。' : '分析完成后，你可以在这里回看当时保存的数据与结论。') }}</p><button v-if="search" class="secondary-button" @click="search = ''">清空搜索</button><button v-else class="secondary-button" @click="workspace.preview = true">浏览界面示例</button></div>
    <p class="gallery-note">{{ workspace.preview ? '当前展示的 3 份报告均为静态界面示例。' : '历史报告展示保存时的结果，不会自动重新查询数据库。' }}</p>
  </div>
</template>
