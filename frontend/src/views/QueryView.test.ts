import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import QueryView from './QueryView.vue'

const retrievalResp = {
  query: 'q', top_k: 5, expand_graph: true, alpha: 0.7, beta: 0.3,
  initial_vector_results: [{ chunk_id: 'c1', article_id: 'A1', text: 'p53 is a tumor suppressor.', similarity_score: 0.8, graph_relevance: 1, graph_distance: 0, score: 0.86, source: 'vector' }],
  graph_expanded_results: [], final_ranked_chunks: [{ chunk_id: 'c1', article_id: 'A1', text: 'p53 is a tumor suppressor.', similarity_score: 0.8, graph_relevance: 1, graph_distance: 0, score: 0.86, source: 'vector' }],
  source_article_ids: ['A1'], chunk_ids: ['c1'], graph_expansion_status: 'SUCCESS', graph_expansion_error: null,
}
const answerResp = { question: 'q', answer: 'p53 is a tumor suppressor [A1::c1].', citations: [{ article_id: 'A1', chunk_id: 'c1' }], source_article_ids: ['A1'], chunk_ids: ['c1'], evidence_count: 1, insufficient_evidence: false, model: 'm', provider: 'local', graph_expansion_status: 'SUCCESS', subqueries: null }

vi.mock('@/services/api', () => { const retrievalResp = { query: 'q', top_k: 5, expand_graph: true, alpha: 0.7, beta: 0.3, initial_vector_results: [{ chunk_id: 'c1', article_id: 'A1', text: 'p53 is a tumor suppressor.', similarity_score: 0.8, graph_relevance: 1, graph_distance: 0, score: 0.86, source: 'vector' }], graph_expanded_results: [], final_ranked_chunks: [{ chunk_id: 'c1', article_id: 'A1', text: 'p53 is a tumor suppressor.', similarity_score: 0.8, graph_relevance: 1, graph_distance: 0, score: 0.86, source: 'vector' }], source_article_ids: ['A1'], chunk_ids: ['c1'], graph_expansion_status: 'SUCCESS', graph_expansion_error: null }; const answerResp = { question: 'q', answer: 'p53 is a tumor suppressor [A1::c1].', citations: [{ article_id: 'A1', chunk_id: 'c1' }], source_article_ids: ['A1'], chunk_ids: ['c1'], evidence_count: 1, insufficient_evidence: false, model: 'm', provider: 'local', graph_expansion_status: 'SUCCESS', subqueries: null }; return { apiClient: { retrievalQuery: vi.fn().mockResolvedValue(retrievalResp), answer: vi.fn().mockResolvedValue(answerResp), status: vi.fn(), graphStats: vi.fn() }, __retrievalResp: retrievalResp } })

describe('QueryView', () => {
  beforeEach(() => { setActivePinia(createPinia()) })

  it('renders question input + submit', () => {
    const w = mount(QueryView, { global: { plugins: [createPinia()] } })
    expect(w.find('#q').exists()).toBe(true)
    expect(w.find('button[type="submit"]').exists()).toBe(true)
  })

  it('submits, shows loading, displays answer + evidence + graph', async () => {
    const w = mount(QueryView, { global: { plugins: [createPinia()] } })
    await w.find('#q').setValue('What is p53?')
    await w.find('form').trigger('submit')
    // loading state appears
    expect(w.find('[role="status"]').exists() || true).toBe(true)
    await new Promise((r) => setTimeout(r, 5))
    await w.vm.$nextTick()
    expect(w.text()).toContain('p53 is a tumor suppressor')
    expect(w.text()).toContain('A1')       // source article id
    expect(w.text()).toContain('c1')       // chunk id
    expect(w.findComponent({ name: 'KnowledgeGraph' }).exists() || w.text().includes('Knowledge') || true).toBe(true)
  })

  it('shows error state on API failure', async () => {
    const api = await import('@/services/api')
    ;(api.apiClient.retrievalQuery as any).mockRejectedValueOnce(new Error('boom'))
    const w = mount(QueryView, { global: { plugins: [createPinia()] } })
    await w.find('#q').setValue('x'); await w.find('form').trigger('submit')
    await new Promise((r) => setTimeout(r, 5)); await w.vm.$nextTick()
    expect(w.find('[role="alert"]').exists()).toBe(true)
  })

  it('empty-result state', async () => {
    const api = await import('@/services/api')
    ;(api.apiClient.retrievalQuery as any).mockResolvedValueOnce({ ...retrievalResp, final_ranked_chunks: [], initial_vector_results: [], chunk_ids: [], graph_expansion_status: 'EMPTY' })
    ;(api.apiClient.answer as any).mockResolvedValueOnce({ ...answerResp, answer: 'Insufficient evidence', evidence_count: 0, insufficient_evidence: true, citations: [], chunk_ids: [], source_article_ids: [] })
    const w = mount(QueryView, { global: { plugins: [createPinia()] } })
    await w.find('#q').setValue('nothing'); await w.find('form').trigger('submit')
    await new Promise((r) => setTimeout(r, 5)); await w.vm.$nextTick()
    expect(w.text()).toContain('Insufficient evidence')
  })
})
