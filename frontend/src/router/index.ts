import { createRouter, createWebHistory } from 'vue-router'

export const router = createRouter({
  history: createWebHistory(),
  scrollBehavior: () => ({ top: 0 }),
  routes: [
    { path: '/', component: () => import('../views/HomeView.vue'), meta: { title: '探索首页' } },
    { path: '/analysis', component: () => import('../views/AnalysisView.vue'), meta: { title: '分析工作台' } },
    { path: '/datasource', component: () => import('../views/DatasourceView.vue'), meta: { title: '数据源' } },
    { path: '/history', component: () => import('../views/HistoryView.vue'), meta: { title: '历史报告' } },
    { path: '/:pathMatch(.*)*', component: () => import('../views/NotFoundView.vue'), meta: { title: '页面未找到' } },
  ],
})
router.afterEach(to => { document.title = `${to.meta.title} · AI Data Analyst` })
