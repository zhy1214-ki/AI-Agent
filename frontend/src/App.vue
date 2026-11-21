<script setup lang="ts">
import { onMounted } from 'vue'
import { BarChart3, Sparkles, PanelTop, Menu, X } from 'lucide-vue-next'
import { ref } from 'vue'
import { useWorkspace } from './stores/workspace'
const workspace = useWorkspace()
const menuOpen = ref(false)
const links = [{ path: '/', name: '首页' }, { path: '/analysis', name: '分析工作台' }, { path: '/datasource', name: '数据源' }, { path: '/history', name: '历史报告' }]
onMounted(() => void workspace.refreshDatabase())
</script>

<template>
  <div class="app-shell">
    <header class="topbar">
      <div class="nav-inner">
        <RouterLink to="/" class="brand" aria-label="AI Data Analyst 首页"><span class="brand-mark"><BarChart3 :size="22" /><Sparkles class="brand-star" :size="12" /></span><span>AI Data <b>Analyst</b></span></RouterLink>
        <nav class="desktop-nav" aria-label="主导航"><RouterLink v-for="link in links" :key="link.path" :to="link.path" :class="{ active: $route.path === link.path }">{{ link.name }}</RouterLink></nav>
        <div class="nav-actions"><span class="version-tag">V0.3 · 第三阶段</span><span class="avatar" aria-label="本地工作空间">A</span><button class="icon-button mobile-menu" :aria-expanded="menuOpen" aria-label="切换导航" @click="menuOpen = !menuOpen"><X v-if="menuOpen" :size="22" /><Menu v-else :size="22" /></button></div>
      </div>
      <nav v-if="menuOpen" class="mobile-nav" aria-label="移动端导航"><RouterLink v-for="link in links" :key="link.path" :to="link.path" @click="menuOpen = false">{{ link.name }}</RouterLink></nav>
    </header>
    <main><RouterView /></main>
    <footer class="app-footer"><span><span class="footer-mark"><PanelTop :size="14" /></span> 让数据探索，更简单一点。</span><span>AI Data Analyst <span class="footer-divider">/</span> 本地工作空间</span></footer>
  </div>
</template>
