import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { router } from './router'

// stub API so no backend needed
vi.mock('@/services/api', () => ({
  apiClient: {
    status: vi.fn().mockResolvedValue({ status: 'ok', app: 'x', neo4j: { reachable: false, uri: '', database: '' }, embedding_model: '', embedding_dimension: 384, embedding_model_loaded: false, llm_provider: 'local', llm_model: 'x', chunking_strategy: 'semantic', semantic_similarity_threshold: 0.85 }),
    graphStats: vi.fn().mockRejectedValue(new Error('no neo4j')),
    health: vi.fn(), graphSubgraph: vi.fn(), chunks: vi.fn(), retrievalQuery: vi.fn(), answer: vi.fn(), decompose: vi.fn(), evaluationResults: vi.fn(),
  },
}))

describe('Application', () => {
  beforeEach(() => { setActivePinia(createPinia()) })

  it('renders shell + landing', async () => {
    const App = (await import('./App.vue')).default
    await router.push('/'); await router.isReady()
    const w = mount(App, { global: { plugins: [router, createPinia()] } })
    await w.vm.$nextTick()
    expect(w.text()).toContain('GraphRAG')
    expect(w.find('nav').exists()).toBe(true)
  })

  it('navigation to /ask renders query form', async () => {
    const App = (await import('./App.vue')).default
    await router.push('/ask'); await router.isReady()
    const w = mount(App, { global: { plugins: [router, createPinia()] } })
    await w.vm.$nextTick(); await new Promise((r) => setTimeout(r, 0))
    expect(w.find('form[aria-label="Ask a scientific question"]').exists()).toBe(true)
    expect(w.find('#q').exists()).toBe(true)
  })

  it('handles API failure gracefully (no crash)', async () => {
    const App = (await import('./App.vue')).default
    await router.push('/dashboard'); await router.isReady()
    const w = mount(App, { global: { plugins: [router, createPinia()] } })
    await w.vm.$nextTick(); await new Promise((r) => setTimeout(r, 10))
    expect(w.exists()).toBe(true)
  })
})
