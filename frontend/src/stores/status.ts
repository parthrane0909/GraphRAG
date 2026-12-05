import { defineStore } from 'pinia'
import { ref } from 'vue'
import { apiClient } from '@/services/api'
import type { GraphStats, StatusResponse } from '@/types'

export const useStatusStore = defineStore('status', () => {
  const status = ref<StatusResponse | null>(null)
  const graphStats = ref<GraphStats | null>(null)
  const recentQueries = ref<string[]>([])
  const loading = ref(false)
  const error = ref<string | null>(null)

  async function loadStatus() {
    try { status.value = await apiClient.status() } catch (e) { error.value = msg(e) }
  }
  async function loadGraphStats() {
    loading.value = true; error.value = null
    try { graphStats.value = await apiClient.graphStats() } catch (e) { error.value = msg(e); graphStats.value = null }
    finally { loading.value = false }
  }
  function pushRecentQuery(q: string) {
    recentQueries.value = [q, ...recentQueries.value.filter((x) => x !== q)].slice(0, 8)
  }
  return { status, graphStats, recentQueries, loading, error, loadStatus, loadGraphStats, pushRecentQuery }
})

function msg(e: unknown): string {
  if (e && typeof e === 'object' && 'message' in e) return String((e as { message: string }).message)
  return 'Request failed'
}
