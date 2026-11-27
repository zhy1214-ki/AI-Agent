<script setup lang="ts">
import { Send, Sparkles } from 'lucide-vue-next'
const model = defineModel<string>({ required: true })
withDefaults(defineProps<{ loading?: boolean; compact?: boolean; loadingText?: string }>(), { loadingText: '正在提交' })
const emit = defineEmits<{ submit: [] }>()
function onKey(event: KeyboardEvent) {
  if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
    event.preventDefault()
    if (model.value.trim()) emit('submit')
  }
}
</script>

<template>
  <form class="question-box" :class="{ compact }" @submit.prevent="model.trim() && emit('submit')">
    <Sparkles class="question-spark" :size="22" />
    <textarea v-model="model" aria-label="数据分析问题" maxlength="2000" :disabled="loading" placeholder="输入你的数据分析问题，例如：分析最近 30 天的销售趋势……" @keydown="onKey" />
    <div class="question-toolbar"><span><kbd>Enter</kbd> 发送 <span class="muted">· Shift + Enter 换行</span></span><button class="primary-button" type="submit" :disabled="!model.trim() || loading"><span v-if="loading" class="spinner" /><Send v-else :size="16" />{{ loading ? loadingText : '开始分析' }}</button></div>
  </form>
</template>
