import axios from 'axios'
import type {
  ChunkListResponse, EvalAggregate, GenerationResponse, GraphStats, HealthResponse,
  RetrievalResponse, StatusResponse,
} from '@/types'

const api = axios.create({ baseURL: '/api/v1', timeout: 120000 })

export const apiClient = {
  health: async (): Promise<HealthResponse> => (await api.get('/health')).data,
  status: async (): Promise<StatusResponse> => (await api.get('/status')).data,
  graphStats: async (): Promise<GraphStats> => (await api.get('/graph/stats')).data,
  graphSubgraph: async (chunkId: string, limit = 50): Promise<{
    chunk_id: string | null
    nodes: import('@/types').GraphNode[]
    edges: import('@/types').GraphEdge[]
    subgraph?: unknown[]
    message?: string | null
  }> => (await api.get('/graph/subgraph', { params: { chunk_id: chunkId, limit } })).data,
  searchChunks: async (query: string, limit = 20): Promise<{ items: Array<{ chunk_id: string; article_id?: string; preview?: string; article_title?: string | null }> }> =>
    (await api.get('/graph/chunks', { params: { query, limit } })).data,
  chunks: async (params: { strategy?: string; article_id?: string; limit?: number; offset?: number } = {}): Promise<ChunkListResponse> =>
    (await api.get('/chunks', { params })).data,
  retrievalQuery: async (body: { query: string; top_k?: number; expand_graph?: boolean; alpha?: number; beta?: number }): Promise<RetrievalResponse> =>
    (await api.post('/retrieval/query', body)).data,
  answer: async (body: { question: string; top_k?: number; expand_graph?: boolean; decompose?: boolean; graph_rerank?: boolean }): Promise<GenerationResponse> =>
    (await api.post('/generation/answer', body)).data,
  decompose: async (question: string, force?: boolean) =>
    (await api.post('/query/decompose', { question, force })).data,
  evaluationResults: async (): Promise<{ artifacts: Record<string, any> }> => (await api.get('/evaluation/results')).data,
}

export type { EvalAggregate }
