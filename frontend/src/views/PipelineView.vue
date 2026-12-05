<script setup lang="ts">
import Reveal from '@/components/common/Reveal.vue'
import PipelineSteps from '@/components/visualization/PipelineSteps.vue'
</script>

<template>
  <div class="max-w-7xl mx-auto px-4 sm:px-6 py-10">
    <Reveal><p class="eyebrow mb-2">Retrieval Pipeline</p></Reveal>
    <Reveal :delay="60"><h1 class="text-3xl font-bold mb-2">How evidence is found</h1></Reveal>
    <Reveal :delay="120"><p class="mb-8 max-w-2xl" style="color:var(--mut)">Question → embedding → vector retrieval → depth-2 graph expansion → dedup → α/β fusion → centrality rerank → grounded generation.</p></Reveal>

    <PipelineSteps />

    <Reveal :delay="120">
      <div class="card p-5 mt-8">
        <h2 class="font-semibold mb-3">Score fusion</h2>
        <div class="grid sm:grid-cols-2 gap-4 text-sm mono">
          <div class="rounded-xl p-3" style="background:var(--field)"><div class="eyebrow mb-1">Retrieval</div>S(c) = α·V(c) + β·G(c)<div class="text-xs mt-1" style="color:var(--mut)">α=0.7 β=0.3 · G=1/(1+d) · max depth 2 · V normalized cosine</div></div>
          <div class="rounded-xl p-3" style="background:var(--field)"><div class="eyebrow mb-1">Centrality (Phase 5)</div>S_final(c) = λ·S + (1−λ)·C(c)<div class="text-xs mt-1" style="color:var(--mut)">λ=0.7 · C normalized · Neo4j GDS PageRank / Betweenness</div></div>
        </div>
      </div>
    </Reveal>
  </div>
</template>
