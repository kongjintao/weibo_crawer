<template>
  <div class="comment-view">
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
      <h2 class="text-center mb-4">查看评论</h2>

      <div class="text-center mb-4">
        <router-link to="/database" class="btn btn-secondary">返回数据库管理</router-link>
      </div>

      <!-- 提示信息 -->
      <div v-if="message" class="alert alert-info text-center">
        {{ message }}
      </div>

      <!-- 评论列表 -->
      <div class="card">
        <div class="card-body">
          <h5>评论列表</h5>
          <ul class="list-group mt-3">
            <li v-for="comment in comments" :key="comment.comment_id" class="list-group-item">
              <p><strong>用户：</strong>{{ comment.user }}</p>
              <p><strong>评论内容：</strong>{{ comment.content }}</p>
              <p><small class="text-muted">评论时间：{{ formatDate(comment.created_at) }}</small></p>

              <button class="btn btn-danger btn-sm mt-2" @click="deleteComment(comment.comment_id)">
                删除评论
              </button>
            </li>
          </ul>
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
      comments: [],
      message: '',
      currentUser: '',
      isAuthenticated: false,
      postId: this.$route.params.postId
    }
  },
  mounted() {
    this.checkAuthStatus()
    this.loadComments()
  },

  methods: {
    async checkAuthStatus() {
      try {
        const res = await axios.get('/api/auth-status')
        this.isAuthenticated = res.data.authenticated
        this.currentUser = res.data.username
      } catch (error) {
        console.error('认证检查失败:', error)
      }
    },
    async loadComments() {
      try {
        const res = await axios.get(`/api/posts/${this.postId}/comments`)
        this.comments = res.data
      } catch (error) {
        this.message = '加载评论失败'
      }
    },
    formatDate(dateString) {
      return new Date(dateString).toLocaleString()
    },
    async deleteComment(commentId) {
      if (!confirm('确定要删除这条评论吗？')) return
      try {
        await axios.delete(`/api/comments/${commentId}`)
        this.comments = this.comments.filter(c => c.comment_id !== commentId)
        this.message = '✅ 评论删除成功'
      } catch (error) {
        this.message = '❌ 删除失败'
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
  }
}
</script>

<style scoped>
.comment-view {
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

.list-group-item {
  padding: 1.5rem;
  margin-bottom: 1rem;
  border-radius: 8px;
  box-shadow: 0 2px 4px rgba(0,0,0,0.05);
}

.list-group-item p {
  margin-bottom: 0.5rem;
}

.btn-danger {
  transition: opacity 0.3s ease;
}

.btn-danger:hover {
  opacity: 0.85;
}

.alert {
  border-radius: 8px;
}
</style>
