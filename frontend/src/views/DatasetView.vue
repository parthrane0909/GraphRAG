<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import Reveal from '@/components/common/Reveal.vue'
import { apiClient } from '@/services/api'
import type { ChunkSummary } from '@/types'

const strategies = ['fixed_token', 'sentence', 'semantic'] as const
const activeStrategy = ref<string>('semantic')
const chunks = ref<ChunkSummary[]>([]); const total = ref(0)
const loading = ref(false); const error = ref<string | null>(null); const query = ref('')
const datasetArtifacts = ref<any>(null)

onMounted(load)
async function load() {
  loading.value = true; error.value = null
  try { const r = await apiClient.chunks({ strategy: activeStrategy.value, limit: 30 }); chunks.value = r.items; total.value = r.total } catch (e) { error.value = msg(e); chunks.value = [] } finally { loading.value = false }
}
function setStrategy(s: string) { activeStrategy.value = s; load() }
function msg(e: unknown): string { return e && typeof e === 'object' && 'message' in e ? String((e as { message: string }).message) : 'Request failed' }
const filtered = computed(() => query.value ? chunks.value.filter((c) => c.text.toLowerCase().includes(query.value.toLowerCase()) || c.chunk_id.includes(query.value)) : chunks.value)

const chunkingInfo = [
  { s: 'fixed_token', t: 'Fixed-token baseline', d: 'Exactly 100 tokens, no overlap.' },
  { s: 'sentence', t: 'Sentence-boundary', d: 'Sentences merged until token limit; order + final chunk preserved.' },
  { s: 'semantic', t: 'Semantic clustering', d: 'all-MiniLM-L6-v2 sentence embeddings; HDBSCAN / agglomerative; noise retained.' },
]
</script>

<template>
  <div class="max-w-7xl mx-auto px-4 sm:px-6 py-10">
    <Reveal><p class="eyebrow mb-2">Dataset &amp; Chunking</p></Reveal>
    <Reveal :delay="60"><h1 class="text-3xl font-bold mb-2">Chunk inspection</h1></Reveal>
    <Reveal :delay="120"><p class="mb-6 max-w-2xl" style="color:var(--mut)">PubMed abstracts · scientific_papers[pubmed] · 5,000 sample · matching PubMedQA. Real chunks only.</p></Reveal>

    <!-- strategy comparison -->
    <div class="grid md:grid-cols-3 gap-4 mb-6">
      <Reveal v-for="(c, i) in chunkingInfo" :key="c.s" :delay="i * 60">
        <button class="card p-5 text-left w-full hover:-translate-y-1 transition-transform" :style="activeStrategy === c.s ? 'border-color:var(--acc)' : ''" @click="setStrategy(c.s)">
          <div class="mono text-xs mb-1" style="color:var(--acc)">{{ c.s }}</div><h3 class="font-semibold mb-1">{{ c.t }}</h3><p class="text-sm" style="color:var(--mut)">{{ c.d }}</p>
        </button>
      </Reveal>
    </div>

    <div class="flex flex-wrap items-center justify-between gap-3 mb-3">
      <div class="mono text-sm" style="color:var(--mut)">{{ total }} chunks · {{ activeStrategy }}</div>
      <input v-model="query" class="rounded-lg p-2 text-sm" style="background:var(--field);color:var(--ink);border:1px solid var(--line)" placeholder="Filter chunks…" aria-label="Filter chunks" />
    </div>

    <div v-if="error" class="card p-4 mb-4" style="border-color:var(--amber);color:var(--amber)" role="alert">{{ error }}</div>
    <div v-if="loading" class="space-y-2"><div v-for="i in 5" :key="i" class="skeleton h-16 rounded-xl" /></div>
    <div v-else-if="!filtered.length" class="card p-10 text-center" style="color:var(--mut)"><p class="font-semibold mb-1" style="color:var(--ink)">No chunks</p><p class="text-sm">Run chunking. No fabricated data.</p></div>
    <ol v-else class="space-y-2">
      <li v-for="c in filtered" :key="c.chunk_id" class="card p-3 text-xs"><div class="mono flex justify-between gap-2 mb-1" style="color:var(--mut)"><span>{{ c.chunk_id }}</span><span>{{ c.article_id }}</span></div><p class="leading-relaxed line-clamp-3" style="color:var(--ink-2)">{{ c.text }}</p></li>
    </ol>
  </div>
</template>

<style scoped>.line-clamp-3 { display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }</style>
