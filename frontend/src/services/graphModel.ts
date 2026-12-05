import type { GraphEdge, GraphNode, RetrievedChunk } from '@/types'

/** Build a scientific subgraph (Article-HAS_CHUNK-Chunk-MENTIONS-Entity) from retrieval + optional entity map. */
export function buildGraphFromChunks(
  chunks: RetrievedChunk[],
  entitiesByChunk: Record<string, Array<{ name: string; type: string }>> = {},
  opts: { maxChunks?: number } = {},
): { nodes: GraphNode[]; edges: GraphEdge[] } {
  const max = opts.maxChunks ?? 24
  const list = chunks.slice(0, max)
  const nodes = new Map<string, GraphNode>()
  const edges: GraphEdge[] = []
  const edgeIds = new Set<string>()

  const addNode = (n: GraphNode) => { if (!nodes.has(n.id)) nodes.set(n.id, n) }
  const addEdge = (e: GraphEdge) => { if (!edgeIds.has(e.id)) { edgeIds.add(e.id); edges.push(e) } }

  for (const c of list) {
    const chunkId = c.chunk_id
    addNode({ id: chunkId, label: short(chunkId), type: 'Chunk', chunk_id: chunkId, article_id: c.article_id, score: c.score })
    if (c.article_id) {
      addNode({ id: c.article_id, label: short(c.article_id), type: 'Article', article_id: c.article_id })
      addEdge({ id: `${c.article_id}->${chunkId}`, source: c.article_id, target: chunkId, label: 'HAS_CHUNK' })
    }
    for (const e of entitiesByChunk[chunkId] ?? []) {
      const eid = `entity::${e.name}::${e.type}`
      addNode({ id: eid, label: e.name, type: 'Entity', name: e.name, entity_type: e.type })
      addEdge({ id: `${chunkId}->${eid}`, source: chunkId, target: eid, label: 'MENTIONS' })
    }
  }
  return { nodes: [...nodes.values()], edges }
}

function short(s: string): string {
  if (s.length <= 18) return s
  const parts = s.split('::')
  return parts.length > 1 ? parts[parts.length - 1] : s.slice(0, 16) + '…'
}
