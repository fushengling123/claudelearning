import { createRouter, createWebHistory } from 'vue-router'

export default createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', redirect: '/dashboard' },
    { path: '/dashboard', component: () => import('../views/Dashboard.vue') },
    { path: '/projects', component: () => import('../views/Projects.vue') },
    { path: '/executions', component: () => import('../views/Executions.vue') },
    { path: '/schedules', component: () => import('../views/Schedule.vue') },
  ]
})
