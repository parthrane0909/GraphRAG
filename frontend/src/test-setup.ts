import { vi } from 'vitest'

// Stub motion-v in jsdom (no layout engine); render plain elements preserving slots.
vi.mock('motion-v', () => {
  const mk = (tag: string) => ({
    name: `motion-${tag}`,
    inheritAttrs: false,
    template: `<${tag} v-bind="$attrs"><slot /></${tag}>`,
  })
  return {
    motion: new Proxy({}, { get: (_t, k) => mk(String(k)) }),
    Motion: mk('div'),
    AnimatePresence: { name: 'AnimatePresence', template: '<slot />' },
    MotionConfig: { name: 'MotionConfig', template: '<slot />' },
  }
})

// jsdom stubs
if (typeof window !== 'undefined') {
  window.scrollTo = vi.fn() as unknown as typeof window.scrollTo
  if (!window.matchMedia) {
    window.matchMedia = vi.fn().mockReturnValue({ matches: true, addEventListener: vi.fn(), removeEventListener: vi.fn(), addListener: vi.fn(), removeListener: vi.fn() }) as unknown as typeof window.matchMedia
  }
}
if (typeof HTMLCanvasElement !== 'undefined') {
  HTMLCanvasElement.prototype.getContext = vi.fn(() => null) as unknown as HTMLCanvasElement['getContext']
}

// stub cytoscape globally
vi.mock('cytoscape', () => {
  const inst = { on: () => {}, elements: () => ({ removeClass: () => {} }), nodes: () => ({ forEach: () => {} }), $id: () => ({ addClass: () => {} }), zoom: () => 1, center: () => {}, fit: () => {}, layout: () => ({ run: () => {} }), destroy: () => {} }
  const fn = vi.fn(() => inst) as unknown as { (): unknown; use: () => void }
  ;(fn as { use: () => void }).use = () => {}
  return { default: fn }
})
vi.mock('cytoscape-dagre', () => ({ default: {} }))
