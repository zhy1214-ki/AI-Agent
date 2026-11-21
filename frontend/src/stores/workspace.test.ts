import { createPinia, setActivePinia } from 'pinia'
import { expect, it, vi } from 'vitest'
import { api } from '../api'
import { useWorkspace } from './workspace'
import type { DatabaseStatus } from '../types'

vi.mock('../api', () => ({ api: { status: vi.fn() }, errorMessage: () => '连接失败' }))

it('navigation waits for an already running database check before reading its status', async () => {
  setActivePinia(createPinia())
  let finish!: (status: DatabaseStatus) => void
  vi.mocked(api.status).mockReturnValue(new Promise(resolve => { finish = resolve }))
  const store = useWorkspace()
  const initialCheck = store.refreshDatabase()
  let navigationFinished = false
  const navigationCheck = store.refreshDatabase().then(() => { navigationFinished = true })
  await Promise.resolve()
  expect(navigationFinished).toBe(false)
  expect(api.status).toHaveBeenCalledTimes(1)
  finish({ database_type: 'MySQL', database_name: 'analyst_demo', status: 'connected', table_count: 5, checked_at: new Date().toISOString(), message: 'ok' })
  await Promise.all([initialCheck, navigationCheck])
  expect(store.database?.status).toBe('connected')
  expect(store.checking).toBe(false)
})
