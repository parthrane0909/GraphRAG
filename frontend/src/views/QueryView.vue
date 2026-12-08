<script setup lang="ts">
import { computed, ref } from 'vue'
import Reveal from '@/components/common/Reveal.vue'
import KnowledgeGraph from '@/components/graph/KnowledgeGraph.vue'
import { apiClient } from '@/services/api'
import { apiErrorMessage } from '@/services/errors'
import { buildGraphFromChunks } from '@/services/graphModel'
import { useStatusStore } from '@/stores/status'
import type { GenerationResponse, RetrievalResponse } from '@/types'

const status = useStatusStore()
const question = ref('What is the role of p53 in cancer?')
const topK = ref(5); const expandGraph = ref(true); const decompose = ref(false); const graphRerank = ref(false)
const loading = ref(false); const error = ref<string | null>(null); const validationMessage = ref('')
const answer = ref<GenerationResponse | null>(null); const retrieval = ref<RetrievalResponse | null>(null)
const selected = ref<string | null>(null); const advancedOpen = ref(false)
const phase = ref<'idle' | 'embedding' | 'retrieval' | 'graph' | 'rerank' | 'generate'>('idle')

const examples = [
  'What is the role of p53 in cancer?',
  'How does DNA damage activate p53?',
  'Compare apoptosis induction by p53 versus MDM2 inhibition.',
  'What is the relationship between CDKN2A and RB?',
]
const phaseLabel = computed(() => ({ idle: 'Idle', embedding: 'Embedding query…', retrieval: 'Searching scientific evidence…', graph: 'Expanding knowledge graph…', rerank: 'Reranking evidence…', generate: 'Generating source-grounded answer…' }[phase.value]))
const graph = computed(() => buildGraphFromChunks(retrieval.value?.final_ranked_chunks ?? []))
const highlightedChunks = computed(() => retrieval.value?.initial_vector_results.map((c) => c.chunk_id) ?? [])
const expandedChunks = computed(() => retrieval.value?.graph_expanded_results.map((c) => c.chunk_id) ?? [])
const hasAnswered = computed(() => Boolean(answer.value || retrieval.value || error.value))
const sourcePreview = computed(() => answer.value?.source_article_ids.slice(0, 8) ?? [])

async function submit() {
  if (loading.value) return
  validationMessage.value = ''
  const trimmed = question.value.trim()
  if (!trimmed) { validationMessage.value = 'Enter a scientific question before submitting.'; return }
  if (trimmed.length > 8000) { validationMessage.value = 'Question is too long. Keep it under 8,000 characters.'; return }
  if (topK.value < 1 || topK.value > 50) { validationMessage.value = 'Top K must be between 1 and 50.'; return }

  loading.value = true; error.value = null; answer.value = null; retrieval.value = null; selected.value = null
  try {
    phase.value = 'embedding'; phase.value = 'retrieval'
    const answerPromise = apiClient.answer({ question: trimmed, top_k: topK.value, expand_graph: expandGraph.value, decompose: decompose.value, graph_rerank: graphRerank.value })
    phase.value = 'generate'; answer.value = await answerPromise; retrieval.value = answer.value.retrieval ?? null
    phase.value = 'idle'; status.pushRecentQuery(trimmed)
  } catch (e) { error.value = msg(e); phase.value = 'idle' }
  finally { loading.value = false }
}
function msg(e: unknown): string { return apiErrorMessage(e) }
function useSuggestion(s: string) { question.value = s; validationMessage.value = '' }
function resetForAnother() { answer.value = null; retrieval.value = null; error.value = null; selected.value = null; question.value = '' }
function statusStyle(st: string): string {
  const col = st === 'FAILED' ? 'var(--amber)' : st === 'DISABLED' ? 'var(--mut)' : 'var(--green)'
  return `background:var(--field);border:1px solid var(--line);color:${col}`
}
</script>

<template>
  <div class="max-w-5xl mx-auto px-4 sm:px-6 py-10 sm:py-14">
    <Reveal><p class="eyebrow mb-3"><span class="acc-dot mr-2" />Scientific research assistant</p></Reveal>
    <Reveal :delay="50"><h1 class="text-3xl sm:text-4xl font-bold tracking-tight mb-3" style="color:var(--ink)">Ask Scientific Literature</h1></Reveal>
    <Reveal :delay="100"><p class="text-base sm:text-lg max-w-3xl mb-8" style="color:var(--mut)">Explore scientific evidence, discover relationships, and generate source-grounded answers from the research knowledge graph.</p></Reveal>

    <form class="card p-4 sm:p-6 mb-5" aria-label="Ask a scientific question" @submit.prevent="submit">
      <label for="q" class="eyebrow mb-3 block">Your scientific question</label>
      <textarea id="q" v-model="question" rows="4" class="w-full rounded-2xl p-4 text-lg leading-relaxed outline-none transition-shadow" style="background:var(--field);color:var(--ink);border:1px solid var(--line)"
        placeholder="e.g. How does p53 regulate DNA damage response, and what happens when TP53 is mutated?" :disabled="loading" :aria-invalid="Boolean(validationMessage)" aria-describedby="question-help question-error"
        @keydown.enter.exact.prevent="submit" @input="validationMessage = ''" />
      <p id="question-help" class="mt-2 text-xs" style="color:var(--mut)">Press Enter to submit · Shift+Enter for a new line</p>
      <p v-if="validationMessage" id="question-error" class="mt-2 text-sm" style="color:var(--amber)" role="alert">{{ validationMessage }}</p>

      <div class="mt-4 flex flex-wrap items-center justify-between gap-3">
        <button type="submit" class="btn px-5" :disabled="loading || !question.trim()" :aria-busy="loading">{{ loading ? 'Searching & answering…' : 'Ask scientific question' }}</button>
        <span v-if="loading" class="mono text-xs" style="color:var(--mut)" aria-live="polite">{{ phaseLabel }}</span>
      </div>

      <details class="mt-5 border-t pt-4" style="border-color:var(--line)" :open="advancedOpen" @toggle="advancedOpen = ($event.target as HTMLDetailsElement).open">
        <summary class="cursor-pointer text-sm font-semibold" style="color:var(--ink-2)">Advanced options <span class="font-normal" style="color:var(--mut)">· retrieval and answer controls</span></summary>
        <div class="mt-4 grid sm:grid-cols-2 gap-4">
          <label class="text-sm"><span class="eyebrow block mb-1">Top K evidence</span><input v-model.number="topK" type="number" min="1" max="50" class="w-full rounded-lg p-2.5" style="background:var(--field);color:var(--ink);border:1px solid var(--line)" :disabled="loading" /><span class="text-xs" style="color:var(--mut)">Number of evidence chunks (1–50).</span></label>
          <label class="text-sm sm:col-span-1 flex items-start gap-2"><input v-model="expandGraph" type="checkbox" class="mt-1" :disabled="loading" /><span><span class="font-medium block">Graph expansion</span><span class="text-xs" style="color:var(--mut)">Include shared-entity chunks, depth 2.</span></span></label>
          <label class="text-sm flex items-start gap-2"><input v-model="decompose" type="checkbox" class="mt-1" :disabled="loading" /><span><span class="font-medium block">Query decomposition</span><span class="text-xs" style="color:var(--mut)">Split complex multi-hop questions into subquestions.</span></span></label>
          <label class="text-sm flex items-start gap-2"><input v-model="graphRerank" type="checkbox" class="mt-1" :disabled="loading" /><span><span class="font-medium block">Centrality reranking</span><span class="text-xs" style="color:var(--mut)">Blend retrieval score with graph centrality.</span></span></label>
        </div>
      </details>
    </form>

    <div class="flex flex-wrap gap-2 mb-8" aria-label="Suggested scientific questions"><span class="text-xs self-center" style="color:var(--mut)">Try:</span>
      <button v-for="e in examples" :key="e" type="button" class="text-xs px-3 py-1.5 rounded-full hover:bg-[var(--hl)] transition-colors" style="border:1px solid var(--line);color:var(--mut)" :disabled="loading" @click="useSuggestion(e)">{{ e }}</button>
    </div>

    <div v-if="loading" class="card p-5 mb-6" role="status" aria-live="polite"><div class="flex items-center gap-3 mb-4"><span class="acc-dot" style="animation:blink 1s infinite" /><span class="mono text-sm" style="color:var(--mut)">{{ phaseLabel }}</span></div><div class="grid sm:grid-cols-3 gap-3"><div class="skeleton h-20" /><div class="skeleton h-20" /><div class="skeleton h-20" /></div></div>

    <div v-if="error" class="card p-4 mb-6" style="border-color:var(--amber);color:var(--amber)" role="alert"><div><strong>Unable to complete your question.</strong><p class="mt-1 text-sm">{{ error }}</p></div><div class="mt-3 flex gap-3"><button class="underline" @click="submit">Retry</button><button class="underline" @click="error = null">Dismiss</button></div></div>

    <template v-if="hasAnswered && !loading">
      <div class="grid lg:grid-cols-2 gap-6 items-start">
        <section aria-label="Generated answer" class="space-y-4">
          <div v-if="answer" class="card p-5 sm:p-6"><div class="flex items-center justify-between gap-3 mb-4"><h2 class="text-lg font-semibold">Answer</h2><span v-if="answer.graph_expansion_status" class="mono text-[11px] px-2 py-0.5 rounded-full" :style="statusStyle(answer.graph_expansion_status)">{{ answer.graph_expansion_status }}</span></div>
            <p v-if="answer.insufficient_evidence" class="mb-3 text-sm px-3 py-2 rounded-lg" style="background:var(--amber-soft);color:var(--amber)">Insufficient evidence — answer flagged.</p>
            <div class="text-sm sm:text-[15px] leading-7 whitespace-pre-wrap" style="color:var(--ink-2)">{{ answer.answer }}</div>
            <div class="mt-4 flex flex-wrap gap-2 text-xs mono" style="color:var(--mut)"><span>evidence {{ answer.evidence_count }}</span><span>·</span><span>model {{ answer.model ?? '—' }}</span><span>·</span><span>{{ answer.provider ?? '—' }}</span></div>
            <div v-if="answer.subqueries?.length" class="mt-4"><div class="eyebrow mb-2">Subquestions</div><ul class="text-sm list-disc pl-5 space-y-1" style="color:var(--mut)"><li v-for="s in answer.subqueries" :key="s">{{ s }}</li></ul></div>
            <div v-if="answer.citations.length" class="mt-5"><div class="eyebrow mb-2">Verified citations</div><div class="flex flex-wrap gap-1.5"><button v-for="c in answer.citations" :key="c.article_id + c.chunk_id" type="button" class="mono text-[11px] px-2 py-1 rounded-lg hover:bg-[var(--hl)]" style="background:var(--field);border:1px solid var(--line)" @click="selected = c.chunk_id">[{{ c.article_id }}::{{ c.chunk_id }}]</button></div></div>
            <div class="mt-5"><div class="eyebrow mb-2">Source articles</div><div class="flex flex-wrap gap-1.5"><span v-for="a in sourcePreview" :key="a" class="mono text-[11px] px-2 py-1 rounded-lg" style="background:var(--field);border:1px solid var(--line)">{{ a }}</span><span v-if="(answer.source_article_ids.length - sourcePreview.length) > 0" class="text-xs self-center" style="color:var(--mut)">+{{ answer.source_article_ids.length - sourcePreview.length }}</span></div></div>
          </div>
          <div v-else-if="!error" class="card p-8 text-center" style="color:var(--mut)"><p class="font-semibold mb-1" style="color:var(--ink)">No answer returned</p><p class="text-sm">No evidence or answer was returned.</p></div>
          <button v-if="answer" type="button" class="btn btn-ghost" @click="resetForAnother">Ask another question</button>
        </section>

        <section aria-label="Retrieved evidence" class="space-y-4"><div class="card p-5"><div class="flex items-center justify-between mb-3"><h2 class="text-lg font-semibold">Supporting evidence</h2><span v-if="retrieval" class="mono text-[11px]" style="color:var(--mut)">α={{ retrieval.alpha }} β={{ retrieval.beta }} · top_k={{ retrieval.top_k }}</span></div>
          <div v-if="retrieval" class="flex flex-wrap gap-3 text-xs mono mb-4" style="color:var(--mut)"><span>vector {{ retrieval.initial_vector_results.length }}</span><span>expanded {{ retrieval.graph_expanded_results.length }}</span><span>final {{ retrieval.final_ranked_chunks.length }}</span><span v-if="retrieval.graph_expansion_status === 'FAILED'" style="color:var(--amber)">expansion failed · vector preserved</span></div>
          <ol v-if="retrieval?.final_ranked_chunks.length" class="space-y-2 max-h-[30rem] overflow-auto pr-1"><li v-for="c in retrieval.final_ranked_chunks" :key="c.chunk_id" class="rounded-lg p-3 text-xs" :style="`border:1px solid var(--line);background:${selected === c.chunk_id ? 'var(--acc-soft)' : 'var(--field)'};cursor:pointer`" @click="selected = c.chunk_id"><div class="flex justify-between gap-2 mono" style="color:var(--mut)"><span class="truncate">{{ c.chunk_id }}</span><span style="color:var(--acc)">S {{ c.score.toFixed(3) }}</span></div><div class="mt-1 flex flex-wrap gap-3 mono" style="color:var(--mut)">V {{ c.similarity_score.toFixed(3) }} · G {{ c.graph_relevance.toFixed(3) }} · d {{ c.graph_distance ?? '—' }} · {{ c.source }}</div><p class="mt-2 leading-relaxed line-clamp-3" style="color:var(--ink-2)">{{ c.text }}</p><p class="mt-2 mono truncate" style="color:var(--mut)">article {{ c.article_id }}<span v-if="c.article_title"> · {{ c.article_title }}</span><span v-if="c.article_pub_date"> · {{ c.article_pub_date }}</span></p></li></ol>
          <p v-else-if="retrieval" class="text-sm" style="color:var(--mut)">No evidence retrieved.</p></div>
          <KnowledgeGraph v-if="retrieval?.final_ranked_chunks.length" :nodes="graph.nodes" :edges="graph.edges" :highlighted-chunks="highlightedChunks" :expanded-chunks="expandedChunks" :selected-id="selected" height="380px" @select="(id) => selected = id" />
          <div v-else-if="retrieval" class="card p-8 text-center text-sm" style="color:var(--mut)">No graph evidence to visualize.</div></section>
      </div>
    </template>
    <div v-else-if="!loading && !error" class="card p-8 text-center" style="color:var(--mut)"><p class="font-semibold mb-1" style="color:var(--ink)">No answer yet</p><p class="text-sm">Submit a scientific question to see a source-grounded answer, retrieved evidence, scores, citations, and graph context.</p></div>
  </div>
</template>

<script lang="ts">export default { name: 'QueryView' }</script>
<style scoped>@keyframes blink { 50% { opacity: 0.3; } } .line-clamp-3 { display:-webkit-box; -webkit-line-clamp:3; -webkit-box-orient:vertical; overflow:hidden; }</style>
