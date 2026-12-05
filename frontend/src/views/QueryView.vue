<script setup lang="ts">
import { computed, ref } from 'vue'
import Reveal from '@/components/common/Reveal.vue'
import KnowledgeGraph from '@/components/graph/KnowledgeGraph.vue'
import { apiClient } from '@/services/api'
import { buildGraphFromChunks } from '@/services/graphModel'
import { useStatusStore } from '@/stores/status'
import type { GenerationResponse, RetrievalResponse } from '@/types'

const status = useStatusStore()
const question = ref('What is the role of p53 in cancer?')
const topK = ref(5)
const expandGraph = ref(true)
const decompose = ref(false)
const graphRerank = ref(false)
const loading = ref(false)
const error = ref<string | null>(null)
const answer = ref<GenerationResponse | null>(null)
const retrieval = ref<RetrievalResponse | null>(null)
const selected = ref<string | null>(null)
const phase = ref<'idle' | 'embedding' | 'retrieval' | 'graph' | 'rerank' | 'generate'>('idle')

const examples = [
  'What is the role of p53 in cancer?',
  'How does DNA damage activate p53?',
  'Compare apoptosis induction by p53 versus MDM2 inhibition.',
  'What is the relationship between CDKN2A and RB?',
]

const graph = computed(() => buildGraphFromChunks(retrieval.value?.final_ranked_chunks ?? []))
const phaseLabel = computed(() => ({ idle: 'Idle', embedding: 'Embedding query…', retrieval: 'Vector retrieval…', graph: 'Graph expansion…', rerank: 'Reranking…', generate: 'Generating grounded answer…' }[phase.value]))
const highlightedChunks = computed(() => retrieval.value?.initial_vector_results.map((c) => c.chunk_id) ?? [])
const expandedChunks = computed(() => retrieval.value?.graph_expanded_results.map((c) => c.chunk_id) ?? [])

async function submit() {
  if (!question.value.trim()) return
  loading.value = true; error.value = null; answer.value = null; retrieval.value = null; selected.value = null
  try {
    phase.value = 'embedding'
    const retrievalPromise = apiClient.retrievalQuery({ query: question.value, top_k: topK.value, expand_graph: expandGraph.value })
    phase.value = 'retrieval'
    retrieval.value = await retrievalPromise
    phase.value = retrieval.value.graph_expansion_status === 'SUCCESS' ? 'graph' : 'rerank'
    // generate
    const genPromise = apiClient.answer({ question: question.value, top_k: topK.value, expand_graph: expandGraph.value, decompose: decompose.value, graph_rerank: graphRerank.value })
    phase.value = 'generate'
    answer.value = await genPromise
    phase.value = 'idle'
    status.pushRecentQuery(question.value)
  } catch (e) {
    error.value = msg(e); phase.value = 'idle'
  } finally { loading.value = false }
}
function statusStyle(st: string): string {
  const ok = st === 'SUCCESS' || st === 'EMPTY'
  const col = st === 'FAILED' ? 'var(--amber)' : st === 'DISABLED' ? 'var(--mut)' : 'var(--green)'
  return `background:var(--field);border:1px solid var(--line);color:${col}`
}
function msg(e: unknown): string { return e && typeof e === 'object' && 'message' in e ? String((e as { message: string }).message) : 'Request failed' }
</script>

<template>
  <div class="max-w-7xl mx-auto px-4 sm:px-6 py-10">
    <Reveal><p class="eyebrow mb-2">Ask Scientific Questions</p></Reveal>
    <Reveal :delay="60"><h1 class="text-3xl font-bold mb-6">Ask</h1></Reveal>

    <form class="card p-5 mb-6" @submit.prevent="submit" aria-label="Ask a scientific question">
      <label for="q" class="eyebrow mb-2 block">Scientific question</label>
      <textarea id="q" v-model="question" rows="2" class="w-full rounded-xl p-3 text-lg outline-none" style="background:var(--field);color:var(--ink);border:1px solid var(--line)"
        placeholder="Ask anything grounded in PubMed evidence…" :disabled="loading" />
      <div class="mt-3 flex flex-wrap items-center gap-3">
        <label class="text-sm flex items-center gap-2" style="color:var(--mut)">top_k
          <input v-model.number="topK" type="number" min="1" max="50" class="w-16 rounded-lg p-1.5" style="background:var(--field);color:var(--ink);border:1px solid var(--line)" :disabled="loading" />
        </label>
        <label class="text-sm flex items-center gap-2" style="color:var(--mut)"><input v-model="expandGraph" type="checkbox" :disabled="loading" /> graph expansion</label>
        <label class="text-sm flex items-center gap-2" style="color:var(--mut)"><input v-model="decompose" type="checkbox" :disabled="loading" /> query decomposition</label>
        <label class="text-sm flex items-center gap-2" style="color:var(--mut)"><input v-model="graphRerank" type="checkbox" :disabled="loading" /> centrality rerank</label>
        <button type="submit" class="btn" :disabled="loading || !question.trim()">{{ loading ? 'Working…' : 'Submit' }}</button>
      </div>
      <div class="mt-3 flex flex-wrap gap-2">
        <button v-for="e in examples" :key="e" type="button" class="text-xs px-3 py-1 rounded-full" style="border:1px solid var(--line);color:var(--mut)" :disabled="loading" @click="question = e">{{ e }}</button>
      </div>
    </form>

    <!-- loading -->
    <div v-if="loading" class="card p-5 mb-6" role="status" aria-live="polite">
      <div class="flex items-center gap-3 mb-3"><span class="acc-dot" style="animation:blink 1s infinite" /><span class="mono text-sm" style="color:var(--mut)">{{ phaseLabel }}</span></div>
      <div class="grid sm:grid-cols-3 gap-3"><div class="skeleton h-20" /><div class="skeleton h-20" /><div class="skeleton h-20" /></div>
    </div>

    <!-- error -->
    <div v-if="error" class="card p-4 mb-6" style="border-color:var(--amber);color:var(--amber)" role="alert">
      <strong>Request failed.</strong> {{ error }} <button class="underline ml-2" @click="submit">Retry</button>
    </div>

    <div class="grid lg:grid-cols-2 gap-6">
      <!-- answer -->
      <section aria-label="Generated answer">
        <div v-if="answer" class="card p-5">
          <div class="flex items-center justify-between mb-3">
            <h2 class="font-semibold">Answer</h2>
            <span v-if="answer.graph_expansion_status" class="mono text-[11px] px-2 py-0.5 rounded-full" :style="statusStyle(answer.graph_expansion_status)">{{ answer.graph_expansion_status }}</span>
          </div>
          <p v-if="answer.insufficient_evidence" class="mb-3 text-sm px-3 py-2 rounded-lg" style="background:var(--amber-soft);color:var(--amber)">Insufficient evidence — answer flagged.</p>
          <div class="text-sm leading-relaxed whitespace-pre-wrap" style="color:var(--ink-2)">{{ answer.answer }}</div>
          <div class="mt-4 flex flex-wrap gap-2 text-xs mono" style="color:var(--mut)">
            <span>evidence {{ answer.evidence_count }}</span><span>·</span><span>model {{ answer.model ?? '—' }}</span><span>·</span><span>{{ answer.provider ?? '—' }}</span>
          </div>
          <div v-if="answer.subqueries?.length" class="mt-3"><div class="eyebrow mb-1">Subquestions</div><ul class="text-sm list-disc pl-5" style="color:var(--mut)"><li v-for="s in answer.subqueries" :key="s">{{ s }}</li></ul></div>
          <div v-if="answer.citations.length" class="mt-4"><div class="eyebrow mb-2">Citations</div>
            <div class="flex flex-wrap gap-1.5"><span v-for="c in answer.citations" :key="c.article_id + c.chunk_id" class="mono text-[11px] px-2 py-1 rounded-lg" style="background:var(--field);border:1px solid var(--line)">[{{ c.article_id }}::{{ c.chunk_id }}]</span></div>
          </div>
          <div class="mt-4"><div class="eyebrow mb-1">Source articles</div><div class="flex flex-wrap gap-1.5"><span v-for="a in answer.source_article_ids.slice(0,12)" :key="a" class="mono text-[11px] px-2 py-1 rounded-lg" style="background:var(--field);border:1px solid var(--line)">{{ a }}</span></div></div>
        </div>
        <div v-else-if="!loading && !error" class="card p-10 text-center" style="color:var(--mut)"><p class="font-semibold mb-1" style="color:var(--ink)">No answer yet</p><p class="text-sm">Submit a scientific question to see grounded evidence + answer.</p></div>
      </section>

      <!-- evidence + graph -->
      <section aria-label="Retrieved evidence">
        <div class="card p-5 mb-4">
          <div class="flex items-center justify-between mb-3"><h2 class="font-semibold">Retrieval</h2><span v-if="retrieval" class="mono text-[11px]" style="color:var(--mut)">α={{ retrieval.alpha }} β={{ retrieval.beta }} · top_k={{ retrieval.top_k }}</span></div>
          <div v-if="retrieval" class="flex flex-wrap gap-3 text-xs mono mb-3" style="color:var(--mut)">
            <span>vector {{ retrieval.initial_vector_results.length }}</span><span>expanded {{ retrieval.graph_expanded_results.length }}</span><span>final {{ retrieval.final_ranked_chunks.length }}</span>
            <span v-if="retrieval.graph_expansion_status === 'FAILED'" style="color:var(--amber)">expansion failed · vector preserved</span>
          </div>
          <ol v-if="retrieval?.final_ranked_chunks.length" class="space-y-2 max-h-72 overflow-auto">
            <li v-for="c in retrieval.final_ranked_chunks" :key="c.chunk_id" class="rounded-lg p-2.5 text-xs" :style="`border:1px solid var(--line);background:${selected === c.chunk_id ? 'var(--acc-soft)' : 'var(--field)'};cursor:pointer`" @click="selected = c.chunk_id">
              <div class="flex justify-between gap-2 mono" style="color:var(--mut)"><span>{{ c.chunk_id }}</span><span style="color:var(--acc)">S {{ c.score.toFixed(3) }}</span></div>
              <div class="mt-1 flex gap-3 mono" style="color:var(--mut)">V {{ c.similarity_score.toFixed(3) }} · G {{ c.graph_relevance.toFixed(3) }} · d {{ c.graph_distance ?? '—' }} · {{ c.source }}</div>
              <p class="mt-1.5 leading-relaxed line-clamp-2" style="color:var(--ink-2)">{{ c.text }}</p>
            </li>
          </ol>
          <p v-else-if="retrieval && !loading" class="text-sm" style="color:var(--mut)">No evidence retrieved.</p>
        </div>
        <KnowledgeGraph v-if="retrieval?.final_ranked_chunks.length" :nodes="graph.nodes" :edges="graph.edges"
          :highlighted-chunks="highlightedChunks" :expanded-chunks="expandedChunks" :selected-id="selected" height="380px" @select="(id) => selected = id" />
        <div v-else-if="retrieval" class="card p-8 text-center text-sm" style="color:var(--mut)">No graph evidence to visualize.</div>
      </section>
    </div>
  </div>
</template>

<script lang="ts">
export default { name: 'QueryView' }
</script>

<style scoped>
@keyframes blink { 50% { opacity: 0.3; } }
.line-clamp-2 { display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
</style>
