<script setup lang="ts">
import { motion } from 'motion-v'

const props = withDefaults(defineProps<{ delay?: number; as?: string }>(), { delay: 0, as: 'div' })
const motionDiv = motion.div
const reduced = typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
</script>

<template>
  <component
    :is="motionDiv"
    :initial="reduced ? { opacity: 1 } : { opacity: 0, y: 18, filter: 'blur(4px)' }"
    :while-in-view="reduced ? { opacity: 1 } : { opacity: 1, y: 0, filter: 'blur(0px)' }"
    :in-view-options="{ once: true, margin: '0px 0px -8% 0px' }"
    :transition="{ duration: reduced ? 0 : 0.6, delay: reduced ? 0 : props.delay / 1000, ease: [0.22, 1, 0.36, 1] }"
  >
    <slot />
  </component>
</template>
