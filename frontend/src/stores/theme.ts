import { defineStore } from 'pinia'
import { ref, watch } from 'vue'

export const useThemeStore = defineStore('theme', () => {
  const theme = ref<'light' | 'dark'>('light')
  function apply(t: 'light' | 'dark') {
    theme.value = t
    document.documentElement.setAttribute('data-theme', t)
    try { localStorage.setItem('graphrag-theme', t) } catch { /* ignore */ }
  }
  function toggle() { apply(theme.value === 'light' ? 'dark' : 'light') }
  function init() {
    let t: 'light' | 'dark' = 'light'
    try { t = (localStorage.getItem('graphrag-theme') as 'light' | 'dark') || t } catch { /* ignore */ }
    apply(t)
  }
  watch(theme, (t) => document.documentElement.setAttribute('data-theme', t))
  return { theme, toggle, init, apply }
})
