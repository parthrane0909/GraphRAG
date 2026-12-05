<script setup lang="ts">
import { onMounted, onUnmounted, ref, watch } from 'vue'

const props = withDefaults(defineProps<{ value: number; duration?: number; decimals?: number }>(), { duration: 1200, decimals: 0 })
const display = ref(0)
let raf = 0

function animate(to: number) {
  cancelAnimationFrame(raf)
  const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
  if (reduced || !Number.isFinite(to)) { display.value = to; return }
  const start = performance.now(); const from = display.value
  const step = (now: number) => {
    const t = Math.min(1, (now - start) / props.duration)
    const eased = 1 - Math.pow(1 - t, 3)
    display.value = from + (to - from) * eased
    if (t < 1) raf = requestAnimationFrame(step)
  }
  raf = requestAnimationFrame(step)
}
onMounted(() => animate(props.value))
watch(() => props.value, (v) => animate(v))
onUnmounted(() => cancelAnimationFrame(raf))
</script>

<template><span>{{ display.toFixed(decimals) }}</span></template>
