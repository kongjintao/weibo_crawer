<template>
  <div class="database-management">
    <!-- 导航栏 -->
    <nav class="navbar navbar-expand-lg navbar-light bg-light">
      <div class="container-fluid">
        <router-link class="navbar-brand" to="/">微博爬虫后台</router-link>
        <div class="collapse navbar-collapse">
          <ul class="navbar-nav ms-auto">
            <li class="nav-item"><router-link class="nav-link" to="/dashboard">主页</router-link></li>
            <li class="nav-item"><router-link class="nav-link" to="/database">数据库管理</router-link></li>
            <li class="nav-item"><router-link class="nav-link" to="/crawler">爬虫控制</router-link></li>
            <li class="nav-item"><router-link class="nav-link" to="/admin">管理员管理</router-link></li>
            <li class="nav-item"><router-link class="nav-link" to="/wordcloud">词云分析</router-link></li>
            <li class="nav-item"><router-link class="nav-link" to="/keyword-manage">关键词管理</router-link></li>
            <li class="nav-item" v-if="isAuthenticated">
              <span class="nav-link disabled">当前用户：{{ currentUser }}</span>
            </li>
            <li class="nav-item" v-if="isAuthenticated">
              <a class="nav-link text-danger" href="#" @click.prevent="logout">退出登录</a>
            </li>
          </ul>
        </div>
      </div>
    </nav>

    <!-- 主体 -->
    <div class="container mt-4">
      <h2 class="text-center mb-4">微博数据库管理</h2>

      <!-- 筛选表单 -->
      <form @submit.prevent="handleFilter" class="card mb-4 p-4">
        <div class="row g-3">
          <div class="col-md-3">
            <input type="text" class="form-control" v-model="filters.keyword" placeholder="关键词" />
          </div>
          <div class="col-md-3">
            <input type="number" class="form-control" v-model="filters.reposts" placeholder="最小转发数" />
          </div>
          <div class="col-md-3">
            <input type="number" class="form-control" v-model="filters.comments" placeholder="最小评论数" />
          </div>
          <div class="col-md-3">
            <input type="number" class="form-control" v-model="filters.likes" placeholder="最小点赞数" />
          </div>
        </div>
        <div class="text-center mt-3">
          <button class="btn btn-primary" type="submit">筛选</button>
        </div>
      </form>

      <!-- 微博卡片列表 -->
      <div class="row g-4">
        <div v-for="post in posts" :key="post.post_id" class="col-md-6">
          <div class="card h-100">
            <div class="card-body">
              <h5>{{ post.keyword }}</h5>
              <p class="text-muted">{{ post.content }}</p>
              <p>
                用户: {{ post.user }}<br>
                转发数: {{ post.reposts }} 评论数: {{ post.comments }} 点赞数: {{ post.likes }}<br>
                发布时间: {{ formatDate(post.created_at) }}
              </p>
              <div class="d-flex justify-content-between">
                <router-link :to="`/comments/${post.post_id}`" class="btn btn-info btn-sm">查看评论</router-link>
                <button class="btn btn-danger btn-sm" @click="confirmDelete(post.post_id)">删除微博</button>
              </div>
            </div>
          </div>
        </div>
      </div>

    </div>
  </div>
</template>

<script>
import axios from 'axios'
export default {
  data() {
    return {
      filters: {
        keyword: '',
        reposts: '',
        comments: '',
        likes: ''
      },
      posts: [],
      currentUser: '',
      isAuthenticated: false
    }
  },

  methods: {
    async checkAuth() {
      const res = await axios.get('/api/auth-status')
      this.isAuthenticated = res.data.authenticated
      this.currentUser = res.data.username
    },
    async loadPosts() {
      try {
        const params = {}
        if (this.filters.keyword) params.keyword = this.filters.keyword
        if (this.filters.reposts) params.reposts = this.filters.reposts
        if (this.filters.comments) params.comments = this.filters.comments
        if (this.filters.likes) params.likes = this.filters.likes

        const res = await axios.get('/api/posts', { params })
        this.posts = res.data
      } catch (error) {
        console.error('加载文章失败:', error)
      }
    },
    async handleFilter() {
      await this.loadPosts()
    },
    formatDate(dateStr) {
      return new Date(dateStr).toLocaleString()
    },
    async confirmDelete(postId) {
      if (confirm('确定要删除这条微博及其评论吗？')) {
        try {
          await axios.delete(`/api/posts/${postId}`)
          this.posts = this.posts.filter(post => post.post_id !== postId)
          alert('✅ 删除成功')
        } catch (error) {
          alert('❌ 删除失败')
        }
      }
    },
    async logout() {
      try {
        await axios.post('/api/logout')
        this.$router.push('/')
      } catch (error) {
        console.error('退出登录失败:', error)
      }
    }
  },
  mounted() {
    this.checkAuth()
    this.loadPosts()
  }
}
</script>

<style scoped>
.database-management {
  background-color: #f8f9fa;
  min-height: 100vh;
  font-family: "Microsoft YaHei", sans-serif;
}

.navbar-brand {
  font-weight: bold;
  color: #1976d2 !important;
}

.nav-link {
  font-size: 1rem;
  color: #333;
}

.nav-link:hover {
  color: #1976d2;
}

.card {
  border-radius: 10px;
  box-shadow: 0 4px 10px rgba(0, 0, 0, 0.05);
}

.btn-info {
  background-color: #17a2b8;
  border: none;
}

.btn-info:hover {
  background-color: #138496;
}
</style>
