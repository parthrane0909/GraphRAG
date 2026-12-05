import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import KnowledgeGraph from './KnowledgeGraph.vue'

const nodes = [
  { id: 'a', label: 'A', type: 'Article' as const },
  { id: 'c1', label: 'c1', type: 'Chunk' as const },
  { id: 'e1', label: 'p53', type: 'Entity' as const },
]
const edges = [
  { id: 'a->c1', source: 'a', target: 'c1', label: 'HAS_CHUNK' },
  { id: 'c1->e1', source: 'c1', target: 'e1', label: 'MENTIONS' },
]

describe('KnowledgeGraph', () => {
  it('mounts with nodes/edges and renders container + controls', async () => {
    const w = mount(KnowledgeGraph, { props: { nodes, edges, height: '300px' } })
    await new Promise((r) => setTimeout(r, 5))
    expect(w.find('[role="img"]').exists()).toBe(true)
    expect(w.find('[aria-label="Zoom in"]').exists()).toBe(true)
    expect(w.find('[aria-label="Zoom out"]').exists()).toBe(true)
    expect(w.find('[aria-label="Fit graph"]').exists()).toBe(true)
  })
  it('handles empty graph', async () => {
    const w = mount(KnowledgeGraph, { props: { nodes: [], edges: [] } })
    await new Promise((r) => setTimeout(r, 5))
    expect(w.exists()).toBe(true)
  })
})
