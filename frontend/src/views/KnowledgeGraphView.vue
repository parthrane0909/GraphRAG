<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import Reveal from '@/components/common/Reveal.vue'
import KnowledgeGraph from '@/components/graph/KnowledgeGraph.vue'
import { apiClient } from '@/services/api'
import { apiErrorMessage } from '@/services/errors'
import type { GraphEdge, GraphNode } from '@/types'

interface ChunkSuggestion { chunk_id: string; article_id?: string; preview?: string; article_title?: string | null }

const chunkId = ref('')
const chunkSearch = ref('')
const suggestions = ref<ChunkSuggestion[]>([])
const nodes = ref<GraphNode[]>([]); const edges = ref<GraphEdge[]>([])
const selected = ref<string | null>(null); const selectedData = ref<Record<string, unknown> | null>(null)
const selectedEdge = ref<string | null>(null); const selectedEdgeData = ref<Record<string, unknown> | null>(null)
const loading = ref(false); const searching = ref(false); const error = ref<string | null>(null); const graphMessage = ref<string | null>(null)

async function loadSample() { await explore(true) }
async function explore(useSample = false) {
  loading.value = true; error.value = null; graphMessage.value = null
  const requested = chunkId.value.trim()
  try {
    const res = await apiClient.graphSubgraph(useSample ? '' : requested, 50)
    nodes.value = Array.isArray(res.nodes) ? res.nodes : []
    edges.value = Array.isArray(res.edges) ? res.edges : []
    selected.value = null; selectedData.value = null; selectedEdge.value = null; selectedEdgeData.value = null
    if (res.chunk_id) chunkId.value = String(res.chunk_id)
    if (res.message) graphMessage.value = String(res.message)
    if (!nodes.value.length && !graphMessage.value) graphMessage.value = requested ? `No graph data found for chunk "${requested}".` : 'No graph data is available.'
  } catch (e) { error.value = msg(e); nodes.value = []; edges.value = [] }
  finally { loading.value = false }
}

async function searchChunks() {
  searching.value = true; error.value = null
  try {
    const res = await apiClient.searchChunks(chunkSearch.value.trim(), 20)
    suggestions.value = res.items ?? []
    if (!suggestions.value.length) graphMessage.value = 'No matching chunks in Neo4j.'
  } catch (e) { error.value = msg(e); suggestions.value = [] }
  finally { searching.value = false }
}

function selectChunk(c: ChunkSuggestion) { chunkId.value = c.chunk_id; suggestions.value = []; chunkSearch.value = ''; explore() }
function msg(e: unknown): string { return apiErrorMessage(e) }
function short(s: string) { return s.length <= 18 ? s : s.split('::').pop() || s.slice(0, 16) + '…' }
function inspectorEntries(data: Record<string, unknown> | null) {
  return Object.entries(data ?? {}).filter(([, v]) => v !== undefined && v !== null && v !== '').slice(0, 18)
}
const highlighted = computed(() => (chunkId.value ? [chunkId.value] : []))
onMounted(async () => { await searchChunks(); await explore(true) })
</script>

<template>
  <div class="max-w-7xl mx-auto px-4 sm:px-6 py-10">
    <Reveal><p class="eyebrow mb-2">Knowledge Graph Explorer</p></Reveal>
    <Reveal :delay="60"><h1 class="text-3xl font-bold mb-2">Knowledge Graph</h1></Reveal>
    <Reveal :delay="120"><p class="mb-6 max-w-3xl" style="color:var(--mut)">A bounded live sample from Neo4j. Pan, zoom, select nodes and relationships. Search real chunks or explore a connected neighborhood.</p></Reveal>

    <form class="card p-4 mb-4 flex flex-wrap gap-3 items-end" @submit.prevent="explore(false)">
      <label class="text-sm flex-1 min-w-[240px]"><span class="eyebrow block mb-1">chunk_id</span>
        <input v-model="chunkId" class="w-full rounded-lg p-2.5" style="background:var(--field);color:var(--ink);border:1px solid var(--line)" placeholder="pubmed-…::semantic::00000" :disabled="loading" /></label>
      <button type="submit" class="btn" :disabled="loading">{{ loading ? 'Loading…' : 'Explore' }}</button>
      <button type="button" class="btn btn-ghost" :disabled="loading" @click="explore(true)">Show sample</button>
    </form>

    <div class="card p-4 mb-4">
      <label class="text-sm block"><span class="eyebrow block mb-1">Find a real chunk</span>
        <div class="flex flex-wrap gap-2">
          <input v-model="chunkSearch" class="flex-1 min-w-[240px] rounded-lg p-2.5" style="background:var(--field);color:var(--ink);border:1px solid var(--line)" placeholder="Search chunk ID, scientific text, article…" :disabled="searching" @keydown.enter.prevent="searchChunks" />
          <button type="button" class="btn btn-ghost" :disabled="searching" @click="searchChunks">{{ searching ? 'Searching…' : 'Search' }}</button>
        </div></label>
      <ul v-if="suggestions.length" class="mt-3 grid gap-1 max-h-56 overflow-auto" aria-label="Chunk search results">
        <li v-for="s in suggestions" :key="s.chunk_id"><button type="button" class="w-full text-left rounded-lg p-2 hover:bg-[var(--hl)]" @click="selectChunk(s)">
          <span class="mono text-xs break-all block">{{ s.chunk_id }}</span><span class="text-xs block truncate" style="color:var(--mut)">{{ s.article_title || s.article_id || '' }} {{ s.preview || '' }}</span>
        </button></li>
      </ul>
    </div>

    <div v-if="error" class="card p-4 mb-4" style="border-color:var(--amber);color:var(--amber)" role="alert"><strong>Graph request failed.</strong> {{ error }} <button class="underline ml-2" @click="explore(false)">Retry</button></div>
    <div v-if="graphMessage && !error" class="card p-4 mb-4 text-sm" style="color:var(--mut)" role="status">{{ graphMessage }}</div>

    <div class="grid lg:grid-cols-3 gap-4">
      <div class="lg:col-span-2"><KnowledgeGraph :nodes="nodes" :edges="edges" :highlighted-chunks="highlighted" :selected-id="selected" height="560px" @select="(id, d) => { selected = id; selectedData = d; selectedEdge = null; selectedEdgeData = null }" @select-edge="(id, d) => { selectedEdge = id; selectedEdgeData = d; selected = null; selectedData = null }" />
        <p v-if="!nodes.length && !loading" class="text-sm mt-3 text-center" style="color:var(--mut)">No real graph nodes match. Try Show sample, search, or check graph ingestion.</p></div>
      <aside class="card p-4 space-y-4" aria-label="Graph inspector">
        <section><div class="eyebrow mb-2">Selected node</div>
          <template v-if="selected"><p class="mono text-sm break-all mb-2">{{ short(selected) }}</p><dl class="text-xs space-y-1"><template v-for="[k, v] in inspectorEntries(selectedData)" :key="k"><dt class="mono" style="color:var(--mut)">{{ k }}</dt><dd class="break-all mb-1" style="color:var(--ink-2)">{{ v }}</dd></template></dl></template>
          <p v-else class="text-sm" style="color:var(--mut)">Click a node to inspect real properties.</p></section>
        <section class="border-t pt-3" style="border-color:var(--line)"><div class="eyebrow mb-2">Relationship</div>
          <template v-if="selectedEdge"><p class="mono text-sm break-all mb-2">{{ selectedEdgeData?.label || 'relationship' }}</p><dl class="text-xs space-y-1"><template v-for="[k, v] in inspectorEntries(selectedEdgeData)" :key="k"><dt class="mono" style="color:var(--mut)">{{ k }}</dt><dd class="break-all mb-1" style="color:var(--ink-2)">{{ v }}</dd></template></dl></template>
          <p v-else class="text-sm" style="color:var(--mut)">Click an edge to inspect type, source, target, expansion and score.</p></section>
        <section class="border-t pt-3" style="border-color:var(--line)"><div class="eyebrow mb-2">Legend / relationships</div><ul class="text-xs space-y-1 mono" style="color:var(--mut)"><li>Article → HAS_CHUNK → Chunk</li><li>Chunk → MENTIONS → Entity</li><li>Chunk → SEMANTIC_SIMILAR → Chunk (cosine &gt; 0.85)</li><li>dashed/green expansion = shared-entity path</li></ul></section>
      </aside>
    </div>
  </div>
</template>
