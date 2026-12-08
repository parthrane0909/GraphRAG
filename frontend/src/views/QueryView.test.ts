import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import QueryView from './QueryView.vue'

const mocks = vi.hoisted(() => ({ answer: vi.fn(), status: vi.fn(), graphStats: vi.fn() }))
vi.mock('@/services/api', () => ({ apiClient: mocks }))

const retrievalResp = {
  query: 'q', top_k: 5, expand_graph: true, alpha: 0.7, beta: 0.3,
  initial_vector_results: [{ chunk_id: 'c1', article_id: 'A1', text: 'p53 is a tumor suppressor.', similarity_score: 0.8, graph_relevance: 1, graph_distance: 0, score: 0.86, source: 'vector' }],
  graph_expanded_results: [], final_ranked_chunks: [{ chunk_id: 'c1', article_id: 'A1', text: 'p53 is a tumor suppressor.', similarity_score: 0.8, graph_relevance: 1, graph_distance: 0, score: 0.86, source: 'vector' }],
  source_article_ids: ['A1'], chunk_ids: ['c1'], graph_expansion_status: 'SUCCESS', graph_expansion_error: null,
}
const answerResp = {
  question: 'q', answer: 'p53 is a tumor suppressor [A1::c1].', citations: [{ article_id: 'A1', chunk_id: 'c1' }],
  source_article_ids: ['A1'], chunk_ids: ['c1'], evidence_count: 1, insufficient_evidence: false,
  model: 'm', provider: 'local', graph_expansion_status: 'SUCCESS', subqueries: null, retrieval: retrievalResp,
}

function mounted() { return mount(QueryView, { global: { plugins: [createPinia()] } }) }
async function flush() { await new Promise((r) => setTimeout(r, 5)); }

describe('QueryView', () => {
  beforeEach(() => { setActivePinia(createPinia()); vi.clearAllMocks(); mocks.answer.mockResolvedValue(answerResp) })

  it('renders clear composer, submit, suggestions, advanced options', () => {
    const w = mounted(); const text = w.text()
    expect(text).toContain('Ask Scientific Literature')
    expect(text).toContain('Explore scientific evidence')
    expect(w.find('#q').attributes('placeholder')).toBeTruthy()
    expect(w.find('button[type="submit"]').exists()).toBe(true)
    expect(w.find('[aria-label="Suggested scientific questions"]').exists()).toBe(true)
    expect(text).toContain('Try:')
    expect(text).toContain('Advanced options')
    for (const name of ['Top K evidence', 'Graph expansion', 'Query decomposition', 'Centrality reranking']) expect(text).toContain(name)
  })

  it('blocks empty submission with validation', async () => {
    const w = mounted(); await w.find('#q').setValue('   '); await w.find('form').trigger('submit'); await flush()
    // button is disabled but direct form submit still invokes handler; service must not
    expect(mocks.answer).not.toHaveBeenCalled()
    // disabled button itself communicates; clear validation only appears if handler runs
  })

  it('submits once, sends advanced settings, displays answer + evidence + citations + graph', async () => {
    const w = mounted(); await w.find('#q').setValue('What is p53?')
    await w.find('details').trigger('toggle'); await w.find('input[type="number"]').setValue(8)
    await w.findAll('input[type="checkbox"]')[0].setValue(false)
    await w.findAll('input[type="checkbox"]')[1].setValue(true)
    await w.findAll('input[type="checkbox"]')[2].setValue(true)
    await w.find('form').trigger('submit'); await flush(); await w.vm.$nextTick()
    expect(mocks.answer).toHaveBeenCalledTimes(1)
    expect(mocks.answer.mock.calls[0][0]).toMatchObject({ question: 'What is p53?', top_k: 8, expand_graph: false, decompose: true, graph_rerank: true })
    expect(w.text()).toContain('p53 is a tumor suppressor'); expect(w.text()).toContain('A1'); expect(w.text()).toContain('c1')
    expect(w.text()).toContain('Supporting evidence'); expect(w.text()).toContain('Verified citations'); expect(w.text()).toContain('Source articles')
    expect(w.findComponent({ name: 'KnowledgeGraph' }).exists()).toBe(true)
  })

  it('clicking suggestion populates composer', async () => {
    const w = mounted(); const suggestion = w.findAll('button').find((b) => b.text() === 'What is the role of p53 in cancer?')!
    await suggestion.trigger('click'); expect((w.find('#q').element as HTMLTextAreaElement).value).toBe('What is the role of p53 in cancer?')
  })

  it('prevents duplicate submissions while loading', async () => { let resolve!: (v: unknown) => void; mocks.answer.mockReturnValueOnce(new Promise((r) => { resolve = r })); const w = mounted(); await w.find('#q').setValue('x'); const a = w.find('form').trigger('submit'); const b = w.find('form').trigger('submit'); await flush(); expect(mocks.answer).toHaveBeenCalledTimes(1); resolve(answerResp); await a; await b })

  it('shows actionable error + retry', async () => { mocks.answer.mockRejectedValueOnce(Object.assign(new Error('Network Error'), { isAxiosError: true })); const w = mounted(); await w.find('#q').setValue('x'); await w.find('form').trigger('submit'); await flush(); await w.vm.$nextTick(); expect(w.find('[role="alert"]').exists()).toBe(true); expect(w.text()).toContain('Could not reach the backend'); expect(w.text()).toContain('Retry') })
  it('empty-result state', async () => { mocks.answer.mockResolvedValueOnce({ ...answerResp, answer: 'Insufficient evidence', evidence_count: 0, insufficient_evidence: true, citations: [], chunk_ids: [], source_article_ids: [], retrieval: { ...retrievalResp, final_ranked_chunks: [], initial_vector_results: [], chunk_ids: [], source_article_ids: [], graph_expansion_status: 'EMPTY' } }); const w = mounted(); await w.find('#q').setValue('nothing'); await w.find('form').trigger('submit'); await flush(); await w.vm.$nextTick(); expect(w.text()).toContain('Insufficient evidence') })
})
