<script setup lang="ts">
import { nextTick, onMounted, onUnmounted, ref, watch, shallowRef } from 'vue'
import type { Core, ElementDefinition, EventObject } from 'cytoscape'
import type { GraphNode, GraphEdge } from '@/types'

const props = withDefaults(defineProps<{
  nodes: GraphNode[]; edges: GraphEdge[]
  highlightedChunks?: string[]; highlightedEntities?: string[]; expandedChunks?: string[]
  selectedId?: string | null; height?: string
}>(), { highlightedChunks: () => [], highlightedEntities: () => [], expandedChunks: () => [], selectedId: null, height: '520px' })

const emit = defineEmits<{
  (e: 'select', id: string | null, data: Record<string, unknown> | null): void
  (e: 'select-edge', id: string | null, data: Record<string, unknown> | null): void
  (e: 'hover', id: string | null): void
}>()
const container = ref<HTMLElement | null>(null)
const cy = shallowRef<Core | null>(null)
const hovered = ref<{ id: string; label: string; type: string } | null>(null)
let resizeObserver: ResizeObserver | null = null
let renderVersion = 0

async function render() {
  if (!container.value) return
  try { await renderInner() } catch (e) { console.warn('graph render failed', e) }
}

async function renderInner() {
  if (!container.value) return
  const version = ++renderVersion
  const cytoscape = (await import('cytoscape')).default
  const dagre = (await import('cytoscape-dagre')).default
  try { (cytoscape as unknown as { use?: (x: unknown) => void }).use?.(dagre) } catch { /* already registered */ }
  const elements: ElementDefinition[] = [
    ...props.nodes.map((n) => ({ data: { ...n } })),
    ...props.edges.map((e) => ({ data: { ...e } })),
  ]
  await nextTick()
  if (version !== renderVersion || !container.value) return
  // Re-render safely without leaking an earlier canvas or event subscriptions.
  cy.value?.destroy(); cy.value = null
  const instance = cytoscape({
    container: container.value,
    elements,
    style: [
      { selector: 'node', style: { 'background-color': '#888', label: 'data(label)', 'font-size': 9, color: '#333', 'text-valign': 'bottom', 'text-margin-y': 4, width: 18, height: 18, 'border-width': 1, 'border-color': '#fff' } },
      { selector: 'node[type="Article"]', style: { 'background-color': '#111', shape: 'round-rectangle', width: 22, height: 22 } },
      { selector: 'node[type="Chunk"]', style: { 'background-color': '#d5001c', shape: 'ellipse', width: 16, height: 16 } },
      { selector: 'node[type="Entity"]', style: { 'background-color': '#4f8a3a', shape: 'diamond', width: 14, height: 14 } },
      { selector: 'edge', style: { width: 1, 'line-color': '#c9cbcf', 'target-arrow-color': '#c9cbcf', 'target-arrow-shape': 'triangle', 'curve-style': 'bezier', opacity: 0.6, 'font-size': 7, label: 'data(label)' } },
      { selector: 'edge[label="MENTIONS"]', style: { 'line-color': '#4f8a3a', 'target-arrow-color': '#4f8a3a' } },
      { selector: 'edge[label="HAS_CHUNK"]', style: { 'line-color': '#111' } },
      { selector: 'edge[label="SEMANTIC_SIMILAR"]', style: { 'line-style': 'dashed', 'line-color': '#d5001c', 'target-arrow-color': '#d5001c' } },
      { selector: '.highlighted', style: { 'border-width': 4, 'border-color': '#d5001c', 'background-color': '#d5001c', width: 24, height: 24, 'z-index': 99 } },
      { selector: '.expanded', style: { 'border-width': 3, 'border-color': '#a8740a', 'z-index': 50 } },
      { selector: '.dim', style: { opacity: 0.2 } },
      { selector: '.selected', style: { 'border-width': 5, 'border-color': '#08080a' } },
      { selector: 'edge.selected', style: { width: 3, opacity: 1, 'line-color': '#d5001c', 'target-arrow-color': '#d5001c' } },
    ],
    layout: { name: 'dagre', rankDir: 'LR', nodeSep: 28, rankSep: 70 } as unknown as import('cytoscape').LayoutOptions,
    minZoom: 0.1, maxZoom: 4, wheelSensitivity: 0.2,
  })
  instance.on('tap', 'node', (evt: EventObject) => { emit('select', evt.target.id(), evt.target.data()) })
  instance.on('tap', 'edge', (evt: EventObject) => { instance.edges().removeClass('selected'); evt.target.addClass('selected'); emit('select-edge', evt.target.id(), evt.target.data()) })
  instance.on('tap', (evt: EventObject) => { if (evt.target === instance) { instance.elements().removeClass('selected'); emit('select', null, null); emit('select-edge', null, null) } })
  instance.on('mouseover', 'node', (evt: EventObject) => { hovered.value = { id: evt.target.id(), label: String(evt.target.data('label')), type: String(evt.target.data('type')) }; emit('hover', evt.target.id()) })
  instance.on('mouseout', 'node', () => { hovered.value = null; emit('hover', null) })
  cy.value = instance
  applyHighlights()
  // Cytoscape requires measured container dimensions; refit after Vue + browser layout.
  requestAnimationFrame(() => {
    try {
      instance.resize?.()
      instance.layout({ name: 'dagre', rankDir: 'LR', nodeSep: 28, rankSep: 70 } as unknown as import('cytoscape').LayoutOptions).run()
      instance.fit(undefined, 30)
    } catch (e) { console.warn('graph layout failed', e) }
  })
}

function applyHighlights() {
  const c = cy.value; if (!c) return
  c.elements().removeClass('highlighted expanded dim selected')
  const hc = new Set(props.highlightedChunks); const he = new Set(props.highlightedEntities); const ex = new Set(props.expandedChunks)
  c.nodes().forEach((n) => {
    const id = n.id(); const type = n.data('type')
    if (hc.has(id) || he.has(id)) n.addClass('highlighted')
    if (ex.has(id)) n.addClass('expanded')
  })
  if (props.selectedId) c.$id(props.selectedId).addClass('selected')
}

onMounted(async () => {
  await nextTick(); await render()
  if (typeof ResizeObserver !== 'undefined' && container.value) {
    resizeObserver = new ResizeObserver(() => { cy.value?.resize(); cy.value?.fit(undefined, 30) })
    resizeObserver.observe(container.value)
  }
})
watch(() => [props.nodes, props.edges], render, { deep: true })
watch(() => [props.highlightedChunks, props.highlightedEntities, props.expandedChunks, props.selectedId], applyHighlights, { deep: true })
onUnmounted(() => { renderVersion++; resizeObserver?.disconnect(); cy.value?.destroy(); cy.value = null })

function zoomIn() { const c = cy.value; if (!c) return; c.zoom({ level: c.zoom() * 1.25, renderedPosition: { x: c.width() / 2, y: c.height() / 2 } }) }
function zoomOut() { const c = cy.value; if (!c) return; c.zoom({ level: c.zoom() / 1.25, renderedPosition: { x: c.width() / 2, y: c.height() / 2 } }) }
function fit() { cy.value?.resize(); cy.value?.fit(undefined, 30) }
function resetLayout() { cy.value?.layout({ name: 'dagre', rankDir: 'LR' } as unknown as import('cytoscape').LayoutOptions).run(); fit() }
</script>

<template>
  <div class="relative panel overflow-hidden" :style="{ height }">
    <div ref="container" class="absolute inset-0" role="img" aria-label="Interactive knowledge graph" />
    <!-- controls -->
    <div class="absolute top-2 right-2 flex flex-col gap-1 z-10">
      <button class="btn btn-ghost" style="padding:0.35rem 0.55rem" aria-label="Zoom in" @click="zoomIn">+</button>
      <button class="btn btn-ghost" style="padding:0.35rem 0.55rem" aria-label="Zoom out" @click="zoomOut">−</button>
      <button class="btn btn-ghost" style="padding:0.35rem 0.55rem;font-size:0.7rem" aria-label="Fit graph" @click="fit">fit</button>
      <button class="btn btn-ghost" style="padding:0.35rem 0.55rem;font-size:0.65rem" aria-label="Reset graph" @click="resetLayout">↺</button>
    </div>
    <!-- legend -->
    <div class="absolute bottom-2 left-2 z-10 card px-2 py-1.5 flex gap-3 text-[11px] mono" style="background:var(--card)">
      <span><span style="color:var(--node-article)">■</span> Article</span>
      <span><span style="color:var(--node-chunk)">●</span> Chunk</span>
      <span><span style="color:var(--node-entity)">◆</span> Entity</span>
      <span class="hidden sm:inline" style="color:var(--mut)">scroll=zoom · drag=pan · click=select</span>
    </div>
    <div v-if="hovered" class="absolute top-2 left-2 z-10 card px-2 py-1 text-xs" style="background:var(--card)">
      <span class="mono" style="color:var(--mut)">{{ hovered.type }}</span> {{ hovered.label }}
    </div>
  </div>
</template>
