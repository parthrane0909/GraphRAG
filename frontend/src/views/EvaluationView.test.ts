import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import EvaluationView from './EvaluationView.vue'

const _unusedReport_unused = {
  aggregate: { n: 2, 'Recall@5': 0.5, 'Recall@10': 1.0, MRR: 0.75, 'ROUGE-L': 0.6, BERTScore: 0.8, aggregation: 'macro' },
  evaluation_config: { dataset: 'x', n_questions_actual: 2 },
  per_question: [{ question_id: 'q1', recall_at_5: 1, recall_at_10: 1, reciprocal_rank: 1, rouge_l: 0.6, bert_score: 0.8 }],
}
vi.mock('@/services/api', () => ({ apiClient: { evaluationResults: vi.fn().mockResolvedValue({ artifacts: { 'evaluation_report.json': { aggregate: { n: 2, 'Recall@5': 0.5, 'Recall@10': 1.0, MRR: 0.75, 'ROUGE-L': 0.6, BERTScore: 0.8, aggregation: 'macro' }, evaluation_config: { dataset: 'x', n_questions_actual: 2 }, per_question: [{ question_id: 'q1', recall_at_5: 1, recall_at_10: 1, reciprocal_rank: 1, rouge_l: 0.6, bert_score: 0.8 }] }, 'phase3_manual_comparison.json': [] } }) } }))

describe('EvaluationView', () => {
  beforeEach(() => setActivePinia(createPinia()))
  it('displays metric names + values + n', async () => {
    const w = mount(EvaluationView, { global: { plugins: [createPinia()] } })
    await new Promise((r) => setTimeout(r, 5)); await w.vm.$nextTick()
    for (const m of ['Recall@5', 'Recall@10', 'MRR', 'ROUGE-L', 'BERTScore']) expect(w.text()).toContain(m)
    expect(w.text()).toContain('0.5000')   // Recall@5
    expect(w.text()).toContain('n = 2')
    expect(w.text()).toContain('q1')
  })
})
