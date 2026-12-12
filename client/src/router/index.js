import { createRouter, createWebHashHistory } from 'vue-router'

const routes = [
  { path: '/',              name: 'login',       component: () => import('@/views/LoginView.vue') },
  { path: '/lobby',         name: 'lobby',       component: () => import('@/views/LobbyView.vue') },
  { path: '/shop',          name: 'shop',        component: () => import('@/views/ShopView.vue') },
  { path: '/collection',    name: 'collection',  component: () => import('@/views/CollectionView.vue') },
  { path: '/deck',          name: 'deck',        component: () => import('@/views/DeckEditorView.vue') },
  { path: '/match',         name: 'match',       component: () => import('@/views/MatchQueueView.vue') },
  { path: '/battle/:matchId', name: 'battle',    component: () => import('@/views/BattleView.vue') },
  { path: '/result/:matchId', name: 'result',    component: () => import('@/views/ResultView.vue') },
  { path: '/leaderboard',   name: 'leaderboard', component: () => import('@/views/LeaderboardView.vue') },
]

export default createRouter({ history: createWebHashHistory(), routes })
