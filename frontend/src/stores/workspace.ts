import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api, errorMessage } from '../api'
import type { DatabaseStatus } from '../types'

export const useWorkspace = defineStore('workspace', () => {
  const preview = ref(true)
  const question = ref('')
  const database = ref<DatabaseStatus | null>(null)
  const databaseError = ref('')
  const checking = ref(false)
  let statusRequest: Promise<void> | null = null
  function refreshDatabase(): Promise<void> {
    if (statusRequest) return statusRequest
    checking.value = true
    databaseError.value = ''
    statusRequest = (async () => {
      try { database.value = await api.status() }
      catch (error) { database.value = null; databaseError.value = errorMessage(error) }
      finally { checking.value = false; statusRequest = null }
    })()
    return statusRequest
  }
  return { preview, question, database, databaseError, checking, refreshDatabase }
})
