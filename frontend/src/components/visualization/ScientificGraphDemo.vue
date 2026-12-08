<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'

// Self-contained animated scientific knowledge graph (illustrative, NOT production data).
const canvas = ref<HTMLCanvasElement | null>(null)
let raf = 0
let cleanupResize: (() => void) | null = null
const reduced = typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches

interface Node { x: number; y: number; vx: number; vy: number; label: string; kind: string; phase: number }
const palette = { article: '#111111', chunk: '#d5001c', entity: '#4f8a3a' }
const LABELS_ENTITY = ['p53', 'TP53', 'cancer', 'apoptosis', 'DNA damage', 'MDM2', 'RB', 'CDKN2A', 'MYC', 'EGFR']
const LABELS_CHUNK = ['chunk·01', 'chunk·02', 'chunk·03', 'chunk·04']

function init() {
  const c = canvas.value; if (!c) return
  const ctx = c.getContext('2d'); if (!ctx) return
  const dpr = Math.min(2, window.devicePixelRatio || 1)
  const resize = () => { const r = c.getBoundingClientRect(); c.width = r.width * dpr; c.height = r.height * dpr; ctx.setTransform(dpr, 0, 0, dpr, 0, 0) }
  resize(); window.addEventListener('resize', resize)
  cleanupResize = resize

  const W = () => c.getBoundingClientRect().width, H = () => c.getBoundingClientRect().height
  const nodes: Node[] = []
  const add = (label: string, kind: string) => nodes.push({ x: Math.random() * W(), y: Math.random() * H(), vx: (Math.random() - 0.5) * 0.3, vy: (Math.random() - 0.5) * 0.3, label, kind, phase: Math.random() * Math.PI * 2 })
  for (let i = 0; i < 3; i++) add(`article·${i + 1}`, 'article')
  for (const l of LABELS_CHUNK) add(l, 'chunk')
  for (const l of LABELS_ENTITY) add(l, 'entity')

  // edges: article->chunk, chunk->entity (simple chain-ish)
  const edges: Array<[number, number]> = []
  for (let i = 3; i < 3 + LABELS_CHUNK.length; i++) edges.push([i % 3, i])
  for (let i = 3 + LABELS_CHUNK.length; i < nodes.length; i++) edges.push([3 + (i % LABELS_CHUNK.length), i])

  let t = 0
  const draw = () => {
    const w = W(), h = H(); ctx.clearRect(0, 0, w, h)
    t += 0.01
    // edges
    ctx.lineWidth = 1
    for (let e = 0; e < edges.length; e++) {
      const a = nodes[edges[e][0]], b = nodes[edges[e][1]]
      const pulse = reduced ? 0.25 : 0.18 + 0.12 * Math.sin(t + e)
      ctx.strokeStyle = `rgba(120,120,120,${pulse})`
      ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke()
      if (!reduced) {
        // traversal pulse along edge
        const k = (t * 0.6 + e * 0.2) % 1
        ctx.fillStyle = 'rgba(213,0,28,0.7)'; ctx.beginPath(); ctx.arc(a.x + (b.x - a.x) * k, a.y + (b.y - a.y) * k, 1.8, 0, Math.PI * 2); ctx.fill()
      }
    }
    // nodes
    for (const n of nodes) {
      if (!reduced) { n.x += n.vx; n.y += n.vy; if (n.x < 20 || n.x > w - 20) n.vx *= -1; if (n.y < 20 || n.y > h - 20) n.vy *= -1 }
      const col = (palette as Record<string, string>)[n.kind] || '#888'
      const r = n.kind === 'article' ? 7 : n.kind === 'chunk' ? 5 : 4
      const glow = reduced ? 1 : 1 + 0.12 * Math.sin(t * 2 + n.phase)
      ctx.fillStyle = col; ctx.globalAlpha = 0.9; ctx.beginPath(); ctx.arc(n.x, n.y, r * glow, 0, Math.PI * 2); ctx.fill(); ctx.globalAlpha = 1
      ctx.fillStyle = 'rgba(8,8,10,0.78)'; ctx.font = '10px DM Mono, monospace'; ctx.fillText(n.label, n.x + 8, n.y + 3)
    }
    if (!reduced) raf = requestAnimationFrame(draw)
  }
  draw()
}
onMounted(init)
onUnmounted(() => { cancelAnimationFrame(raf); if (cleanupResize) window.removeEventListener('resize', cleanupResize); cleanupResize = null })
</script>

<template>
  <div class="panel relative overflow-hidden" style="height:420px">
    <canvas ref="canvas" class="absolute inset-0 w-full h-full" role="img" aria-label="Animated scientific knowledge graph demonstration" />
    <div class="absolute top-3 left-3 eyebrow">live · illustrative · scientific KG</div>
  </div>
</template>
