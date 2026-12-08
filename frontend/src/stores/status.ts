import { defineStore } from 'pinia'
import { ref } from 'vue'
import { apiClient } from '@/services/api'
import { apiErrorMessage } from '@/services/errors'
import type { GraphStats, StatusResponse } from '@/types'

export type ConnectionState = 'checking' | 'connected' | 'degraded' | 'offline'

export const useStatusStore = defineStore('status', () => {
  const status = ref<StatusResponse | null>(null)
  const graphStats = ref<GraphStats | null>(null)
  const graphError = ref<string | null>(null)
  const recentQueries = ref<string[]>([])
  const loading = ref(false)
  const error = ref<string | null>(null)
  const backendOnline = ref(false)
  const connectionState = ref<ConnectionState>('checking')

  async function loadStatus() {
    connectionState.value = connectionState.value === 'offline' ? 'checking' : connectionState.value
    try {
      await apiClient.health()                 // independently verify backend API
      const next = await apiClient.status()
      backendOnline.value = true
      status.value = next
      error.value = null
      const serviceFailure = !next.neo4j?.reachable || !next.embedding_model_loaded ||
        next.llm?.reachable === false || next.overall_status === 'degraded'
      connectionState.value = serviceFailure ? 'degraded' : 'connected'
    } catch (e) {
      backendOnline.value = false
      status.value = null
      error.value = msg(e)
      connectionState.value = 'offline'
    }
  }

  async function loadGraphStats() {
    loading.value = true; graphError.value = null
    try { graphStats.value = await apiClient.graphStats() } catch (e) { graphError.value = msg(e); graphStats.value = null }
    finally { loading.value = false }
  }

  function pushRecentQuery(q: string) {
    recentQueries.value = [q, ...recentQueries.value.filter((x) => x !== q)].slice(0, 8)
  }
  return { status, graphStats, recentQueries, loading, error, graphError, backendOnline, connectionState,
    loadStatus, loadGraphStats, pushRecentQuery }
})

function msg(e: unknown): string { return apiErrorMessage(e) }
