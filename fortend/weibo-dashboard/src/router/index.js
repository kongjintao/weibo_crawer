import { createRouter, createWebHistory } from 'vue-router'
import Login from '@/views/Login.vue'
import Dashboard from '@/views/Dashboard.vue'
import DatabaseManagement from '@/views/Database_management.vue'
import CrawlerControl from '@/views/Crawler_control.vue'
import AdminManagement from '@/views/Manage_admin.vue'
import CommentView from '@/views/View_comments.vue'
import WordcloudAnalysis from '@/views/Wordcloud_analysis.vue'
import KeywordManagement from '@/views/Keyword_management.vue'

const routes = [
  { path: '/', name: 'Login', component: Login },
  { path: '/dashboard', name: 'Dashboard', component: Dashboard },
  { path: '/database', name: 'Database_management', component: DatabaseManagement },
  { path: '/crawler', name: 'Crawler_control', component: CrawlerControl },
  { path: '/admin', name: 'Manage_admin', component: AdminManagement },
  { path: '/comments/:postId', name: 'View_comments', component: CommentView },
  { path: '/wordcloud', name: 'Wordcloud_analysis', component: WordcloudAnalysis },
  { path: '/keyword-manage', name: 'Keyword_management', component: KeywordManagement }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

export default router
