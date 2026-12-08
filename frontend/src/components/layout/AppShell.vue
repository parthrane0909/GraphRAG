<script setup lang="ts">
import { computed, onMounted, onUnmounted } from 'vue'
import { useRoute, RouterLink } from 'vue-router'
import ThemeToggle from './ThemeToggle.vue'
import { useStatusStore } from '@/stores/status'
import { useThemeStore } from '@/stores/theme'

const route = useRoute()
const status = useStatusStore()
const theme = useThemeStore()

const nav = [
  { to: '/', label: 'Overview', name: 'landing' },
  { to: '/dashboard', label: 'Dashboard', name: 'dashboard' },
  { to: '/ask', label: 'Ask', name: 'ask' },
  { to: '/graph', label: 'Knowledge Graph', name: 'graph' },
  { to: '/pipeline', label: 'Pipeline', name: 'pipeline' },
  { to: '/evaluation', label: 'Evaluation', name: 'evaluation' },
  { to: '/dataset', label: 'Dataset & Chunking', name: 'dataset' },
]
const isActive = (name: string) => route.name === name

const connectionLabel = computed(() => ({
  checking: 'Checking', connected: 'Connected', degraded: 'Degraded', offline: 'Offline',
}[status.connectionState]))
const connectionColor = computed(() => {
  if (status.connectionState === 'connected') return 'var(--green)'
  if (status.connectionState === 'checking') return 'var(--amber)'
  if (status.connectionState === 'degraded') return 'var(--amber)'
  return 'var(--acc)'
})
let poll: ReturnType<typeof setInterval> | null = null

async function refreshStatus() { await status.loadStatus() }
onMounted(() => {
  theme.init(); void status.loadStatus(); void status.loadGraphStats()
  poll = setInterval(() => void refreshStatus(), 15000)
})
onUnmounted(() => { if (poll) clearInterval(poll); poll = null })
</script>

<template>
  <div class="min-h-screen flex flex-col">
    <header class="sticky top-0 z-40 backdrop-blur" style="background:color-mix(in srgb, var(--bg) 82%, transparent); border-bottom:1px solid var(--line)">
      <nav class="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4" aria-label="Primary">
        <RouterLink to="/" class="flex items-center gap-2 font-bold tracking-tight" style="color:var(--ink)">
          <span class="acc-dot" style="width:10px;height:10px" />
          <span class="hidden sm:inline">GraphRAG<span style="color:var(--acc)">·</span>Science</span>
          <span class="sm:hidden">GraphRAG</span>
        </RouterLink>
        <ul class="hidden lg:flex items-center gap-1">
          <li v-for="n in nav" :key="n.to">
            <RouterLink :to="n.to" class="px-3 py-1.5 rounded-full text-sm transition-colors"
              :style="isActive(n.name) ? 'color:var(--ink);background:var(--hl)' : 'color:var(--mut)'"
              :aria-current="isActive(n.name) ? 'page' : undefined">{{ n.label }}</RouterLink>
          </li>
        </ul>
        <div class="flex items-center gap-2">
          <span class="hidden md:inline-flex items-center gap-1.5 mono text-xs" style="color:var(--mut)"
            :title="`API: ${status.backendOnline ? 'connected' : 'offline'} · Neo4j: ${status.status?.neo4j?.reachable ? 'connected' : 'offline'} · Embedding: ${status.status?.embedding_model_loaded ? 'connected' : 'degraded'} · LLM: ${status.status?.llm?.status ?? 'checking'}`">
            <span :style="`width:7px;height:7px;border-radius:99px;background:${connectionColor}`" />
            {{ connectionLabel }}
          </span>
          <ThemeToggle />
          <details class="lg:hidden relative">
            <summary class="btn btn-ghost" style="padding:0.5rem 0.85rem;list-style:none;cursor:pointer" aria-label="Open navigation">Menu</summary>
            <ul class="absolute right-0 mt-2 card p-2 w-56" style="background:var(--card)">
              <li v-for="n in nav" :key="n.to"><RouterLink :to="n.to" class="block px-3 py-2 rounded-lg text-sm" style="color:var(--ink)">{{ n.label }}</RouterLink></li>
            </ul>
          </details>
        </div>
      </nav>
    </header>

    <main class="flex-1">
      <router-view v-slot="{ Component }">
        <transition name="page" mode="out-in"><component :is="Component" /></transition>
      </router-view>
    </main>

    <footer class="border-t" style="border-color:var(--line)">
      <div class="max-w-7xl mx-auto px-4 sm:px-6 py-8 flex flex-col sm:flex-row items-center justify-between gap-3 text-sm" style="color:var(--mut)">
        <span class="mono text-xs">GraphRAG for Scientific Literature · PubMed · Neo4j · all-MiniLM-L6-v2</span>
        <span class="mono text-xs">No fabricated data · evidence-grounded</span>
      </div>
    </footer>
  </div>
</template>
