<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElTable, ElTableColumn } from 'element-plus/es/components/table/index'
import { ElDrawer } from 'element-plus/es/components/drawer/index'
import { Database, RefreshCw, ShieldCheck, Table2, KeyRound, LockKeyhole, Info, Search, ChevronRight, Check } from 'lucide-vue-next'
import { api, errorMessage } from '../api'
import { useWorkspace } from '../stores/workspace'
import { exampleSchema } from '../data/examples'
import type { SchemaResponse, TableInfo } from '../types'
import { formatDate } from '../utils/format'
const workspace = useWorkspace()
const schema = ref<SchemaResponse | null>(null)
const schemaError = ref('')
const loading = ref(false)
const preview = ref(false)
const selected = ref<TableInfo | null>(null)
const drawerOpen = ref(false)
const filter = ref('')
const connected = computed(() => workspace.database?.status === 'connected')
const tables = computed(() => (preview.value ? exampleSchema.tables : schema.value?.tables || []).filter(table => table.name.toLowerCase().includes(filter.value.toLowerCase()) || table.comment.includes(filter.value)))
async function refresh() {
  loading.value = true; schemaError.value = ''
  await workspace.refreshDatabase()
  try { schema.value = connected.value ? await api.schema() : null }
  catch (cause) { schemaError.value = errorMessage(cause); schema.value = null }
  finally { loading.value = false }
}
function openTable(table: TableInfo) { selected.value = table; drawerOpen.value = true }
onMounted(refresh)
</script>

<template>
  <div class="page-width inner-page">
    <div class="breadcrumb"><RouterLink to="/">工作空间</RouterLink><span>/</span><span>数据源</span></div>
    <div class="page-heading"><div><div class="section-kicker">CONNECTED DATA</div><h1>好洞察，从好数据开始。</h1><p>连接你的业务数据，让每一个问题都有据可依。</p></div><button class="secondary-button" :disabled="loading" @click="refresh"><RefreshCw :size="16" :class="{ spinning: loading }" />{{ loading ? '检测中' : '重新检测' }}</button></div>
    <section class="datasource-card card"><div class="datasource-top"><div class="datasource-identity"><div class="mysql-icon large"><Database :size="34" /></div><div><div class="inline-heading"><h2>{{ workspace.database?.database_name || 'analyst_demo' }}</h2><span class="database-chip">MySQL 8.0</span></div><p>电商业务演示数据源</p></div></div><span class="connection-tag" :class="{ connected }"><i />{{ loading ? '检测中' : connected ? '连接正常' : workspace.database?.status === 'not_configured' ? '待配置' : '无法连接' }}</span></div><div class="datasource-stats"><div><span>数据库类型</span><strong>MySQL</strong></div><div><span>可查询数据表</span><strong>{{ connected ? workspace.database?.table_count : '—' }}<small v-if="connected"> 张</small></strong></div><div><span>访问模式</span><strong><LockKeyhole :size="15" />预配置只读账户</strong></div><div><span>最近检测</span><strong class="checked-time">{{ workspace.database ? formatDate(workspace.database.checked_at) : '尚未完成检测' }}</strong></div></div><div class="datasource-note"><Info :size="16" />{{ workspace.databaseError || workspace.database?.message || '正在检测后端服务与连接配置。' }}</div></section>
    <div class="section-heading tables-heading"><div><h2>数据结构 <span class="count-pill">{{ tables.length }}</span></h2><p>只展示已授权的业务表与字段。</p></div><label class="search-field"><Search :size="17" /><input v-model="filter" placeholder="搜索数据表…" aria-label="搜索数据表" /></label></div>
    <div class="schema-mode"><label class="preview-toggle"><input v-model="preview" type="checkbox" />查看表结构界面示例</label><span v-if="preview" class="example-badge">示例结构 · 并非数据库读取结果</span></div>
    <p v-if="schemaError && !preview" class="error-text" role="alert">{{ schemaError }}</p>
    <div class="table-cards" v-if="tables.length"><button v-for="table in tables" :key="table.name" class="table-card card" @click="openTable(table)"><div class="table-icon"><Table2 :size="22" /></div><div class="table-info"><h3>{{ table.name }}</h3><p>{{ table.comment }}</p><span>{{ table.columns.length }} 个字段<span v-if="preview"> · 界面示例</span></span></div><span class="table-open">查看结构<ChevronRight :size="15" /></span></button></div>
    <div v-else class="empty-state card"><Database :size="32" /><h3>{{ filter ? '没有匹配的数据表' : '等待连接你的数据源' }}</h3><p>{{ filter ? '尝试使用其他表名或说明进行搜索。' : '请先按运行文档配置只读账户，或查看表结构界面示例。' }}</p><button v-if="!filter" class="secondary-button" @click="preview = true">浏览示例结构</button></div>
    <div class="security-grid"><div><ShieldCheck :size="22" /><h3>独立只读账户</h3><p>Agent 与应用数据使用不同账户，隔离业务数据的访问权限。</p></div><div><KeyRound :size="22" /><h3>凭证留在本地</h3><p>连接信息通过服务端环境变量维护，页面不展示密码和连接字符串。</p></div><div><Check :size="22" /><h3>明确的授权范围</h3><p>数据结构接口仅列出配置允许访问的五张演示业务表。</p></div></div>
    <ElDrawer v-model="drawerOpen" :title="`${selected?.name || ''} · 表结构${preview ? '示例' : ''}`" size="min(680px, 100vw)"><template v-if="selected"><p class="drawer-description">{{ selected.comment }} · {{ selected.columns.length }} 个字段</p><ElTable :data="selected.columns"><ElTableColumn label="字段" min-width="140"><template #default="{ row }"><span class="field-name"><KeyRound v-if="row.primary_key" :size="13" />{{ row.name }}</span></template></ElTableColumn><ElTableColumn prop="data_type" label="类型" min-width="145" /><ElTableColumn label="可空" width="65"><template #default="{ row }">{{ row.nullable ? '是' : '否' }}</template></ElTableColumn><ElTableColumn prop="comment" label="说明" min-width="140" /></ElTable></template></ElDrawer>
  </div>
</template>
