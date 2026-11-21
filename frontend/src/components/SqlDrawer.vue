<script setup lang="ts">
import { computed } from 'vue'
import { ElDrawer } from 'element-plus/es/components/drawer/index'
import { ElMessage } from 'element-plus/es/components/message/index'
import { Copy, Code2 } from 'lucide-vue-next'
import type { AnalysisReport } from '../types'
const open = defineModel<boolean>({ required: true })
const props = defineProps<{ report: AnalysisReport }>()
const tokens = computed(() => props.report.generated_sql.split(/(--[^\n]*|'[^']*'|\b(?:SELECT|FROM|WHERE|JOIN|ON|AS|AND|OR|IN|GROUP BY|ORDER BY|DESC|ASC|LIMIT|SUM|COUNT|DATE|CURDATE|INTERVAL|DAY)\b)/gi).map(text => ({ text, kind: text.startsWith('--') ? 'comment' : text.startsWith("'") ? 'string' : /^(SELECT|FROM|WHERE|JOIN|ON|AS|AND|OR|IN|GROUP BY|ORDER BY|DESC|ASC|LIMIT|SUM|COUNT|DATE|CURDATE|INTERVAL|DAY)$/i.test(text) ? 'keyword' : '' })))
async function copy() {
  try { await navigator.clipboard.writeText(props.report.generated_sql); ElMessage.success('SQL 已复制') }
  catch { ElMessage.error('无法访问剪贴板，请手动选择并复制。') }
}
</script>
<template>
  <ElDrawer v-model="open" title="SQL 详情" size="min(560px, 100vw)">
    <div class="drawer-notice"><Code2 :size="18" />{{ report.status === 'example' ? '界面示例 SQL · 未执行' : '只读查询 · 仅供查看与复制' }}</div>
    <div class="sql-toolbar"><span>MySQL</span><button class="text-button" @click="copy"><Copy :size="14" />复制 SQL</button></div>
    <pre class="sql-code"><code><span v-for="(token, index) in tokens" :key="index" :class="token.kind">{{ token.text }}</span></code></pre>
    <dl class="sql-info"><div><dt>执行状态</dt><dd>{{ report.status === 'example' ? '未执行（示例）' : report.status }}</dd></div><div><dt>查询耗时</dt><dd>{{ report.status === 'example' ? '—' : `${report.execution_time_ms} ms` }}</dd></div><div><dt>{{ report.status === 'example' ? '示例数据行数' : '返回行数' }}</dt><dd>{{ report.query_result.row_count }}</dd></div></dl>
  </ElDrawer>
</template>
