<script setup lang="ts">
import { RouterLink } from 'vue-router'
</script>
<template>
  <div class="max-w-7xl mx-auto px-4 py-24 text-center" style="color:var(--mut)">
    <p class="eyebrow mb-2">404</p>
    <h1 class="text-3xl font-bold mb-3" style="color:var(--ink)">Page not found</h1>
    <RouterLink to="/" class="btn">Back to overview</RouterLink>
  </div>
</template>
