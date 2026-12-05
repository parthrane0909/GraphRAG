<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import Reveal from '@/components/common/Reveal.vue'
import { apiClient } from '@/services/api'
import type { EvalAggregate } from '@/types'

const loading = ref(false); const error = ref<string | null>(null)
const artifacts = ref<Record<string, any>>({})
onMounted(load)

async function load() {
  loading.value = true; error.value = null
  try { artifacts.value = (await apiClient.evaluationResults()).artifacts } catch (e) { error.value = msg(e) } finally { loading.value = false }
}
function msg(e: unknown): string { return e && typeof e === 'object' && 'message' in e ? String((e as { message: string }).message) : 'Request failed' }

const report = computed(() => artifacts.value['evaluation_report.json'] ?? null)
const aggregate = computed<EvalAggregate | null>(() => report.value?.aggregate ?? null)
const perQuestion = computed<any[]>(() => report.value?.per_question ?? [])
const config = computed(() => report.value?.evaluation_config ?? null)
const phase3 = computed(() => artifacts.value['phase3_manual_comparison.json'] ?? null)
const metrics = computed(() => [
  { k: 'Recall@5', v: aggregate.value?.['Recall@5'] }, { k: 'Recall@10', v: aggregate.value?.['Recall@10'] },
  { k: 'MRR', v: aggregate.value?.MRR }, { k: 'ROUGE-L', v: aggregate.value?.['ROUGE-L'] }, { k: 'BERTScore', v: aggregate.value?.BERTScore },
])
</script>

<template>
  <div class="max-w-7xl mx-auto px-4 sm:px-6 py-10">
    <Reveal><p class="eyebrow mb-2">Evaluation</p></Reveal>
    <Reveal :delay="60"><h1 class="text-3xl font-bold mb-2">Quantitative evaluation</h1></Reveal>
    <Reveal :delay="120"><p class="mb-6 max-w-2xl" style="color:var(--mut)">Recall@5 · Recall@10 · MRR · ROUGE-L · BERTScore on matching PubMedQA. Article-level gold. No fabricated results.</p></Reveal>

    <div v-if="error" class="card p-4 mb-4" style="border-color:var(--amber);color:var(--amber)" role="alert">{{ error }}</div>
    <div v-if="loading" class="grid sm:grid-cols-3 lg:grid-cols-5 gap-4"><div v-for="i in 5" :key="i" class="card p-5"><div class="skeleton h-4 w-20 mb-3" /><div class="skeleton h-8 w-16" /></div></div>

    <template v-else-if="aggregate">
      <div class="grid sm:grid-cols-3 lg:grid-cols-5 gap-4">
        <Reveal v-for="(m, i) in metrics" :key="m.k" :delay="i * 50"><div class="card p-5"><div class="eyebrow mb-2">{{ m.k }}</div><div class="text-3xl font-bold">{{ m.v === null || m.v === undefined ? '—' : (typeof m.v === 'number' ? m.v.toFixed(4) : m.v) }}</div></div></Reveal>
      </div>
      <p class="text-sm mt-4 mono" style="color:var(--mut)">n = {{ aggregate.n }} matching questions · {{ aggregate.aggregation }}</p>
      <div v-if="config" class="card p-4 mt-4 text-xs mono" style="color:var(--mut)"><div class="eyebrow mb-2">Evaluation configuration</div><pre class="whitespace-pre-wrap">{{ JSON.stringify(config, null, 2) }}</pre></div>

      <div v-if="perQuestion.length" class="card p-4 mt-4 overflow-auto">
        <div class="eyebrow mb-3">Per-question scores</div>
        <table class="w-full text-xs"><thead><tr style="color:var(--mut)"><th class="text-left p-1">QID</th><th class="p-1">R@5</th><th class="p-1">R@10</th><th class="p-1">RR</th><th class="p-1">ROUGE-L</th><th class="p-1">BERT</th></tr></thead>
          <tbody><tr v-for="q in perQuestion" :key="q.question_id" style="border-top:1px solid var(--line)"><td class="p-1 mono">{{ q.question_id }}</td><td class="p-1">{{ q.recall_at_5?.toFixed(3) }}</td><td class="p-1">{{ q.recall_at_10?.toFixed(3) }}</td><td class="p-1">{{ q.reciprocal_rank?.toFixed(3) }}</td><td class="p-1">{{ q.rouge_l?.toFixed(3) }}</td><td class="p-1">{{ q.bert_score?.toFixed(3) ?? '—' }}</td></tr></tbody></table>
      </div>
    </template>

    <div v-else class="card p-10 text-center" style="color:var(--mut)"><p class="font-semibold mb-1" style="color:var(--ink)">No evaluation results yet</p><p class="text-sm">Run <span class="mono">scripts/evaluate.py</span>. Matching PubMedQA count subject to availability; no fabricated metrics.</p></div>

    <!-- Phase 3 manual comparison -->
    <div v-if="phase3?.length" class="card p-4 mt-6 overflow-auto">
      <div class="eyebrow mb-3">Phase 3 — manual comparison (expand off vs on)</div>
      <table class="w-full text-xs"><thead><tr style="color:var(--mut)"><th class="text-left p-1">QID</th><th class="text-left p-1">Question</th><th class="p-1">off</th><th class="p-1">on</th></tr></thead>
        <tbody><tr v-for="r in phase3" :key="r.question_id" style="border-top:1px solid var(--line)"><td class="p-1 mono">{{ r.question_id }}</td><td class="p-1">{{ r.question }}</td><td class="p-1">{{ r.retrieved_chunk_ids_off?.length }}</td><td class="p-1">{{ r.retrieved_chunk_ids_on?.length }}</td></tr></tbody></table>
    </div>
  </div>
</template>
