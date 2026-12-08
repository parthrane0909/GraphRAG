<script setup lang="ts">
import { computed, onMounted } from 'vue'
import Reveal from '@/components/common/Reveal.vue'
import AnimatedCounter from '@/components/common/AnimatedCounter.vue'
import { useStatusStore } from '@/stores/status'

const status = useStatusStore()
onMounted(() => { status.loadStatus(); status.loadGraphStats() })

const stats = computed(() => status.graphStats?.stats ?? null)
const tiles = computed(() => [
  { label: 'Articles', value: stats.value?.articles ?? null },
  { label: 'Chunks', value: stats.value?.chunks ?? null },
  { label: 'Entities', value: stats.value?.entities ?? null },
  { label: 'MENTIONS', value: stats.value?.mentions ?? null },
  { label: 'SEMANTIC_SIMILAR', value: stats.value?.semantic_similar ?? null },
  { label: 'HAS_CHUNK', value: stats.value?.has_chunk ?? null },
])
const embeddingDim = computed(() => status.graphStats?.embeddings?.embedding_dimension ?? status.status?.embedding_dimension ?? null)
const badEmb = computed(() => status.graphStats?.embeddings?.chunks_with_bad_or_missing_embedding ?? null)
</script>

<template>
  <div class="max-w-7xl mx-auto px-4 sm:px-6 py-10">
    <Reveal><p class="eyebrow mb-2">Overview</p></Reveal>
    <Reveal :delay="60"><h1 class="text-3xl font-bold mb-2">Dashboard</h1></Reveal>
    <Reveal :delay="120"><p class="mb-8" style="color:var(--mut)">Real backend data. Unavailable values are shown honestly.</p></Reveal>

    <!-- pipeline status -->
    <Reveal :delay="180">
      <div class="grid sm:grid-cols-2 lg:grid-cols-4 gap-3 mb-8">
        <div class="card p-4"><div class="eyebrow mb-1">Backend API</div><div class="font-semibold" :style="`color:${status.backendOnline ? 'var(--green)' : 'var(--amber)'}`">{{ status.backendOnline ? 'Connected' : 'Offline' }}</div></div>
        <div class="card p-4"><div class="eyebrow mb-1">Neo4j</div><div class="font-semibold" :style="`color:${status.status?.neo4j?.reachable ? 'var(--green)' : 'var(--amber)'}`">{{ status.status?.neo4j?.reachable ? 'Connected' : 'Offline' }}</div></div>
        <div class="card p-4"><div class="eyebrow mb-1">Embedding</div><div class="font-semibold mono text-sm">{{ status.status?.embedding?.status ?? (status.status?.embedding_model_loaded ? 'Connected' : 'Degraded') }}<div class="text-xs" style="color:var(--mut)">{{ status.status?.embedding_model ?? '—' }}</div></div></div>
        <div class="card p-4"><div class="eyebrow mb-1">Ollama / LLM</div><div class="font-semibold mono text-sm">{{ status.status?.llm?.status ?? 'checking' }}<div class="text-xs" style="color:var(--mut)">{{ status.status?.llm_provider ?? '—' }} · {{ status.status?.llm_model ?? '—' }}</div></div></div>
      </div>
    </Reveal>

    <p v-if="status.error || status.graphError" class="card p-4 mb-6" style="border-color:var(--amber);color:var(--amber)" role="alert">{{ status.error || status.graphError }}</p>

    <div v-if="status.loading" class="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
      <div v-for="i in 6" :key="i" class="card p-5"><div class="skeleton h-4 w-24 mb-3" /><div class="skeleton h-8 w-20" /></div>
    </div>

    <div v-else-if="!stats" class="card p-10 text-center" style="color:var(--mut)">
      <p class="mb-2 font-semibold" style="color:var(--ink)">No graph statistics available</p>
      <p class="text-sm">Start Neo4j and run ingestion (<span class="mono">scripts/build_graph.py</span>). No fabricated numbers shown.</p>
    </div>

    <div v-else>
      <div class="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
        <Reveal v-for="(t, i) in tiles" :key="t.label" :delay="i * 50">
          <div class="card p-5 hover:-translate-y-1 transition-transform duration-200">
            <div class="eyebrow mb-2">{{ t.label }}</div>
            <div class="text-3xl font-bold"><AnimatedCounter v-if="t.value !== null" :value="t.value" /><span v-else>—</span></div>
          </div>
        </Reveal>
      </div>

      <div class="grid sm:grid-cols-2 gap-4 mt-4">
        <div class="card p-5"><div class="eyebrow mb-2">Embedding dimension</div><div class="text-3xl font-bold">{{ embeddingDim ?? '—' }}</div></div>
        <div class="card p-5"><div class="eyebrow mb-2">Chunks with bad / missing embedding</div><div class="text-3xl font-bold" :style="`color:${badEmb ? 'var(--amber)' : 'var(--green)'}`">{{ badEmb ?? '—' }}</div></div>
      </div>

      <!-- recent queries -->
      <div class="card p-5 mt-4">
        <div class="eyebrow mb-3">Recent queries</div>
        <ul v-if="status.recentQueries.length" class="space-y-1.5 text-sm"><li v-for="q in status.recentQueries" :key="q" class="truncate" style="color:var(--ink-2)">{{ q }}</li></ul>
        <p v-else class="text-sm" style="color:var(--mut)">No queries yet this session.</p>
      </div>
    </div>
  </div>
</template>
