<script setup lang="ts">
import { useThemeStore } from '@/stores/theme'
const theme = useThemeStore()
</script>

<template>
  <button class="btn btn-ghost" style="padding:0.5rem 0.85rem" aria-label="Toggle color theme" @click="theme.toggle()">
    <span aria-hidden="true">{{ theme.theme === 'light' ? '☾' : '☀' }}</span>
    <span class="mono" style="font-size:0.72rem;text-transform:uppercase">{{ theme.theme }}</span>
  </button>
</template>
