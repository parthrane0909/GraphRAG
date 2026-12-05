import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'

const routes: RouteRecordRaw[] = [
  { path: '/', name: 'landing', component: () => import('@/views/LandingView.vue') },
  { path: '/dashboard', name: 'dashboard', component: () => import('@/views/DashboardView.vue') },
  { path: '/ask', name: 'ask', component: () => import('@/views/QueryView.vue') },
  { path: '/graph', name: 'graph', component: () => import('@/views/KnowledgeGraphView.vue') },
  { path: '/pipeline', name: 'pipeline', component: () => import('@/views/PipelineView.vue') },
  { path: '/evaluation', name: 'evaluation', component: () => import('@/views/EvaluationView.vue') },
  { path: '/dataset', name: 'dataset', component: () => import('@/views/DatasetView.vue') },
  { path: '/:pathMatch(.*)*', name: 'not-found', component: () => import('@/views/NotFoundView.vue') },
]

export const router = createRouter({ history: createWebHistory(), routes, scrollBehavior: () => ({ top: 0 }) })
