<script setup lang="ts">
import { RouterLink } from 'vue-router'
import Reveal from '@/components/common/Reveal.vue'
import ScientificGraphDemo from '@/components/visualization/ScientificGraphDemo.vue'
import PipelineSteps from '@/components/visualization/PipelineSteps.vue'

const features = [
  { t: 'Semantic chunking', b: 'Three strategies: fixed-token (100, no overlap), sentence-boundary, semantic clustering.' },
  { t: 'Scientific knowledge graph', b: 'Neo4j: Article · Chunk · Entity; HAS_CHUNK · MENTIONS · SEMANTIC_SIMILAR (>0.85).' },
  { t: 'Graph-enhanced retrieval', b: 'Vector index + depth-2 traversal + dedup + α/β fusion + GDS centrality reranking.' },
  { t: 'Grounded generation', b: 'Evidence-only answers, citations, insufficient-evidence, provider abstraction.' },
  { t: 'Query decomposition', b: 'Multi-hop questions split into subquestions; merged + deduplicated evidence.' },
  { t: 'Quantitative evaluation', b: 'Recall@5 · Recall@10 · MRR · ROUGE-L · BERTScore on matching PubMedQA.' },
]
</script>

<template>
  <div>
    <!-- distinctive intro / hero -->
    <section class="max-w-7xl mx-auto px-4 sm:px-6 pt-10 sm:pt-16 pb-12 grid lg:grid-cols-2 gap-10 items-center">
      <div>
        <Reveal><p class="eyebrow mb-4"><span class="acc-dot mr-2" />GraphRAG for Scientific Literature</p></Reveal>
        <Reveal :delay="80">
          <h1 class="font-bold tracking-tight leading-[1.05]" style="font-size:clamp(2.2rem,5vw,4rem);color:var(--ink)">
            Evidence you can <span style="color:var(--acc)">trace</span>,<br />answers you can <span style="color:var(--acc)">trust</span>.
          </h1>
        </Reveal>
        <Reveal :delay="160">
          <p class="mt-5 text-lg leading-relaxed max-w-xl" style="color:var(--mut)">
            A premium Graph-based Retrieval-Augmented Generation system over PubMed abstracts.
            Semantic chunking + Neo4j knowledge graph + vector search + graph traversal + reranking + grounded LLM — every claim linked to its source.
          </p>
        </Reveal>
        <Reveal :delay="240">
          <div class="mt-7 flex flex-wrap gap-3">
            <RouterLink to="/ask" class="btn">Ask a scientific question →</RouterLink>
            <RouterLink to="/pipeline" class="btn btn-ghost">See the pipeline</RouterLink>
            <RouterLink to="/graph" class="btn btn-ghost">Explore the graph</RouterLink>
          </div>
        </Reveal>
        <Reveal :delay="300"><p class="mt-6 mono text-xs" style="color:var(--mut)">PubMed · all-MiniLM-L6-v2 (384) · Neo4j 5.26 + APOC + GDS · no fabricated data</p></Reveal>
      </div>
      <Reveal :delay="120"><ScientificGraphDemo /></Reveal>
    </section>

    <!-- progressive storytelling: pipeline -->
    <section class="max-w-7xl mx-auto px-4 sm:px-6 py-14">
      <Reveal><p class="eyebrow mb-3">Sequential explanation</p></Reveal>
      <Reveal :delay="60"><h2 class="text-2xl sm:text-3xl font-bold mb-8" style="color:var(--ink)">How evidence reaches the answer</h2></Reveal>
      <PipelineSteps />
    </section>

    <!-- feature grid -->
    <section class="max-w-7xl mx-auto px-4 sm:px-6 py-14">
      <Reveal><p class="eyebrow mb-3">What it does</p></Reveal>
      <Reveal :delay="60"><h2 class="text-2xl sm:text-3xl font-bold mb-8" style="color:var(--ink)">Six research capabilities, one pipeline</h2></Reveal>
      <div class="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
        <Reveal v-for="(f, i) in features" :key="f.t" :delay="i * 60">
          <article class="card p-5 h-full"><h3 class="font-semibold mb-1.5">{{ f.t }}</h3><p class="text-sm" style="color:var(--mut)">{{ f.b }}</p></article>
        </Reveal>
      </div>
    </section>

    <!-- final CTA (not a sales form) -->
    <section class="max-w-7xl mx-auto px-4 sm:px-6 py-14">
      <Reveal>
        <div class="card p-8 sm:p-12 text-center" style="background:var(--ink);color:var(--card);border-color:var(--ink)">
          <h2 class="text-2xl sm:text-3xl font-bold mb-3">Ask a scientific question</h2>
          <p class="mb-6" style="color:color-mix(in srgb, var(--card) 70%, transparent)">Get a grounded answer with inspectable evidence and an interactive knowledge graph.</p>
          <RouterLink to="/ask" class="btn" style="background:var(--acc);color:#fff">Open Ask →</RouterLink>
        </div>
      </Reveal>
    </section>
  </div>
</template>
