<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import Reveal from '@/components/common/Reveal.vue'
import KnowledgeGraph from '@/components/graph/KnowledgeGraph.vue'
import { apiClient } from '@/services/api'
import type { GraphEdge, GraphNode } from '@/types'

const chunkId = ref('')
const nodes = ref<GraphNode[]>([])
const edges = ref<GraphEdge[]>([])
const selected = ref<string | null>(null)
const selectedData = ref<Record<string, unknown> | null>(null)
const loading = ref(false)
const error = ref<string | null>(null)

async function load() {
  if (!chunkId.value.trim()) return
  loading.value = true; error.value = null
  try {
    const res = await apiClient.graphSubgraph(chunkId.value.trim(), 50)
    buildFromSubgraph(res.subgraph)
  } catch (e) { error.value = msg(e); nodes.value = []; edges.value = [] }
  finally { loading.value = false }
}

function buildFromSubgraph(sub: any[]) {
  const n = new Map<string, GraphNode>(); const e: GraphEdge[] = []; const eid = new Set<string>()
  const addN = (x: GraphNode) => { if (!n.has(x.id)) n.set(x.id, x) }
  const addE = (x: GraphEdge) => { if (!eid.has(x.id)) { eid.add(x.id); e.push(x) } }
  for (const row of sub ?? []) {
    const chunk = String(row.chunk); const article = row.article ? String(row.article) : null
    addN({ id: chunk, label: short(chunk), type: 'Chunk', chunk_id: chunk })
    if (article) { addN({ id: article, label: short(article), type: 'Article' }); addE({ id: `${article}->${chunk}`, source: article, target: chunk, label: 'HAS_CHUNK' }) }
    for (const ent of row.entities ?? []) { const id = `entity::${ent}`; addN({ id, label: String(ent), type: 'Entity', name: String(ent) }); addE({ id: `${chunk}->${id}`, source: chunk, target: id, label: 'MENTIONS' }) }
    for (const rel of row.related ?? []) { if (rel) { addN({ id: String(rel), label: short(String(rel)), type: 'Chunk' }); addE({ id: `${chunk}->${rel}`, source: chunk, target: String(rel), label: 'SEMANTIC_SIMILAR' }) } }
  }
  nodes.value = [...n.values()]; edges.value = e
}

function short(s: string) { return s.length <= 18 ? s : s.split('::').pop() || s.slice(0, 16) + '…' }
function msg(e: unknown): string { return e && typeof e === 'object' && 'message' in e ? String((e as { message: string }).message) : 'Request failed' }
const highlighted = computed(() => (chunkId.value ? [chunkId.value] : []))
onMounted(() => { /* nothing */ })
</script>

<template>
  <div class="max-w-7xl mx-auto px-4 sm:px-6 py-10">
    <Reveal><p class="eyebrow mb-2">Knowledge Graph Explorer</p></Reveal>
    <Reveal :delay="60"><h1 class="text-3xl font-bold mb-2">Knowledge Graph</h1></Reveal>
    <Reveal :delay="120"><p class="mb-6" style="color:var(--mut)">Interactive nodes &amp; edges from Neo4j. Pan, zoom, select, hover. Real data only.</p></Reveal>

    <form class="card p-4 mb-4 flex flex-wrap gap-3 items-end" @submit.prevent="load">
      <label class="text-sm flex-1 min-w-[240px]"><span class="eyebrow block mb-1">chunk_id</span>
        <input v-model="chunkId" class="w-full rounded-lg p-2.5" style="background:var(--field);color:var(--ink);border:1px solid var(--line)" placeholder="pubmed-…::semantic::00000" :disabled="loading" /></label>
      <button type="submit" class="btn" :disabled="loading || !chunkId.trim()">{{ loading ? 'Loading…' : 'Explore' }}</button>
    </form>

    <div v-if="error" class="card p-4 mb-4" style="border-color:var(--amber);color:var(--amber)" role="alert">{{ error }}</div>

    <div class="grid lg:grid-cols-3 gap-4">
      <div class="lg:col-span-2"><KnowledgeGraph :nodes="nodes" :edges="edges" :highlighted-chunks="highlighted" :selected-id="selected" height="520px" @select="(id, d) => { selected = id; selectedData = d }" />
        <p v-if="!nodes.length && !loading" class="text-sm mt-3 text-center" style="color:var(--mut)">Enter a chunk_id to explore its neighborhood. No fabricated graph shown.</p></div>
      <aside class="card p-4" aria-label="Selected node">
        <div class="eyebrow mb-2">Selected</div>
        <template v-if="selected"><p class="mono text-sm break-all mb-2">{{ selected }}</p><dl class="text-xs space-y-1"><template v-for="(v, k) in selectedData" :key="k"><dt class="mono" style="color:var(--mut)">{{ k }}</dt><dd class="break-all mb-1" style="color:var(--ink-2)">{{ v }}</dd></template></dl></template>
        <p v-else class="text-sm" style="color:var(--mut)">Click a node to inspect.</p>
        <div class="mt-4 border-t pt-3" style="border-color:var(--line)"><div class="eyebrow mb-2">Relationships</div>
          <ul class="text-xs space-y-1 mono" style="color:var(--mut)"><li>Article → HAS_CHUNK → Chunk</li><li>Chunk → MENTIONS → Entity</li><li>Chunk → SEMANTIC_SIMILAR → Chunk (cosine &gt; 0.85)</li></ul></div>
      </aside>
    </div>
  </div>
</template>
