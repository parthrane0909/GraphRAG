<script setup lang="ts">
import Reveal from '@/components/common/Reveal.vue'
const steps = [
  { k: '01', title: 'Semantic chunking', body: 'Abstracts split into fixed-token, sentence-boundary, or semantic-clustered chunks.', icon: '⊞' },
  { k: '02', title: 'Sentence embeddings', body: 'all-MiniLM-L6-v2 → 384-dim vectors stored on Chunk.embedding.', icon: '⟿' },
  { k: '03', title: 'Scientific entity extraction', body: 'SciSpacy extracts typed entities; conservative normalization; (Chunk)-[:MENTIONS]->(Entity).', icon: '◇' },
  { k: '04', title: 'Neo4j knowledge graph', body: 'Article · Chunk · Entity; HAS_CHUNK · MENTIONS · SEMANTIC_SIMILAR (cosine > 0.85).', icon: '❖' },
  { k: '05', title: 'Vector + graph retrieval', body: 'Vector index top-k → depth-2 traversal → dedup → S = αV + βG rerank.', icon: '⌖' },
  { k: '06', title: 'Graph centrality reranking', body: 'Neo4j GDS PageRank / Betweenness; S_final = λ·S + (1−λ)·C.', icon: '⟁' },
  { k: '07', title: 'Query decomposition', body: 'Lightweight LLM splits multi-hop questions; merge + dedup evidence.', icon: '⑂' },
  { k: '08', title: 'Grounded LLM answer', body: 'Evidence-grounded; cites article::chunk; flags insufficient evidence.', icon: '✎' },
]
</script>

<template>
  <div class="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
    <Reveal v-for="(s, i) in steps" :key="s.k" :delay="i * 70">
      <article class="card p-5 h-full hover:-translate-y-1 transition-transform duration-200" style="box-shadow:var(--shadow)">
        <div class="flex items-center justify-between mb-3">
          <span class="mono text-xs" style="color:var(--acc)">{{ s.k }}</span>
          <span style="color:var(--mut);font-size:1.3rem" aria-hidden="true">{{ s.icon }}</span>
        </div>
        <h3 class="font-semibold mb-1.5" style="color:var(--ink)">{{ s.title }}</h3>
        <p class="text-sm leading-relaxed" style="color:var(--mut)">{{ s.body }}</p>
      </article>
    </Reveal>
  </div>
</template>
