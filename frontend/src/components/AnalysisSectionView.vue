<script setup lang="ts">
import { computed, ref } from 'vue'
import { ElAlert } from 'element-plus/es/components/alert/index'
import { ElTable, ElTableColumn } from 'element-plus/es/components/table/index'
import type { AnalysisReport, AnalysisSection } from '../types'
import ChartView from './ChartView.vue'
import SqlDrawer from './SqlDrawer.vue'
import { formatCell, formatMetricValue } from '../utils/format'
const props = defineProps<{ section: AnalysisSection; report: AnalysisReport }>()
const sqlOpen = ref(false)
const data = computed(() => ({ columns: props.section.columns, rows: props.section.rows, row_count: props.section.row_count }))
const sqlReport = computed<AnalysisReport>(() => ({
  ...props.report, generated_sql: props.section.generated_sql,
  execution_time_ms: props.section.execution_time_ms, status: props.section.status,
  query_result: data.value,
}))
</script>

<template>
  <section class="analysis-section" :data-section-id="section.id">
    <div class="section-heading">
      <div><h2>{{ section.title }}</h2><p>{{ section.status === 'failed' ? '未完成' : section.summary }}</p></div>
      <button v-if="section.generated_sql" class="secondary-button" @click="sqlOpen = true">查看区块 SQL</button>
    </div>
    <ElAlert v-if="section.status === 'failed'" :title="(section.error?.message || '区块执行失败') + ' · 阶段：' + (section.error?.stage || 'unknown')" type="warning" :closable="false" show-icon />
    <template v-else>
      <section class="metric-grid">
        <div v-for="metric in section.metrics" :key="metric.label" class="metric-card card"><span>{{ metric.label }}</span><strong :title="String(metric.value)"><span class="metric-number">{{ formatMetricValue(metric) }}</span><small>{{ metric.unit }}</small></strong></div>
      </section>
      <section class="card chart-panel">
        <div class="card-heading"><h3>{{ section.chart_spec?.title || '数据表格' }}</h3></div>
        <ChartView v-if="section.chart_spec && section.rows.length" :spec="section.chart_spec" :data="data" />
        <p v-else class="muted">当前结果不适合绘图，保留实际数据表格。</p>
      </section>
      <section class="card detail-panel">
        <div class="card-heading"><h3>区块数据明细 · {{ section.row_count }} 行</h3></div>
        <ElTable :data="section.rows" max-height="420" empty-text="本次查询没有返回数据">
          <ElTableColumn v-for="column in section.columns" :key="column" :label="column" :prop="column" min-width="150"><template #default="scope">{{ formatCell(scope.row[column]) }}</template></ElTableColumn>
        </ElTable>
        <p v-for="warning in section.warnings" :key="warning" class="muted">{{ warning }}</p>
      </section>
    </template>
    <SqlDrawer v-model="sqlOpen" :report="sqlReport" />
  </section>
</template>
