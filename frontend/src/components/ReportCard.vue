<script setup lang="ts">
import { FileChartColumn, Clock3, Ellipsis } from 'lucide-vue-next'
import type { HistoryItem } from '../types'
import ChartView from './ChartView.vue'
import { formatDate } from '../utils/format'
defineProps<{ report: HistoryItem; example?: boolean }>()
</script>
<template>
  <RouterLink class="report-card" :to="{ path: '/analysis', query: example ? { example: report.analysis_id } : { id: report.analysis_id } }">
    <div class="report-chart"><span class="report-type">{{ ({ line: '趋势分析', bar: '排名分析', pie: '占比分析', donut: '占比分析' })[report.chart_config?.type || 'line'] }}</span><Ellipsis class="report-ellipsis" :size="18" /><ChartView v-if="report.chart_config" :spec="report.chart_config" :data="report.query_result" mini /><div v-else class="empty-chart"><FileChartColumn :size="32" /></div></div>
    <div class="report-card-body"><span v-if="report.status === 'partial'" class="example-badge">不完整报告</span><h3>{{ report.title }}</h3><p>{{ report.summary }}</p><div class="report-card-meta"><span><Clock3 :size="13" />{{ example ? '界面示例 · 非实际报告' : formatDate(report.created_at) }}</span><span class="open-report">查看报告</span></div></div>
  </RouterLink>
</template>
