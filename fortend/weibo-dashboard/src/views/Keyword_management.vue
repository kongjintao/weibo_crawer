<template>
  <div class="keyword-management">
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
      <h2 class="text-center mb-4">关键词管理</h2>

      <!-- 统计数据卡片 -->
      <div class="row mb-4">
        <div class="col-md-4">
          <div class="card text-center h-100">
            <div class="card-body">
              <h5 class="card-title">关键词总数</h5>
              <p class="card-text fs-1">{{ keywordStats.total }}</p>
            </div>
          </div>
        </div>
        <div class="col-md-4">
          <div class="card text-center h-100">
            <div class="card-body">
              <h5 class="card-title">微博总数</h5>
              <p class="card-text fs-1">{{ keywordStats.posts }}</p>
            </div>
          </div>
        </div>
        <div class="col-md-4">
          <div class="card text-center h-100">
            <div class="card-body">
              <h5 class="card-title">评论总数</h5>
              <p class="card-text fs-1">{{ keywordStats.comments }}</p>
            </div>
          </div>
        </div>
      </div>

      <!-- 关键词列表 -->
      <div class="card">
        <div class="card-header d-flex justify-content-between align-items-center">
          <h5 class="mb-0">所有关键词</h5>
          <div class="d-flex gap-2">
            <input
              type="text"
              class="form-control form-control-sm"
              v-model="searchKeyword"
              placeholder="搜索关键词"
              @input="filterKeywords"
            />
            <button class="btn btn-sm btn-primary" @click="loadKeywords">刷新</button>
          </div>
        </div>
        <div class="card-body">
          <div v-if="loading" class="text-center py-4">
            <div class="spinner-border text-primary" role="status">
              <span class="visually-hidden">Loading...</span>
            </div>
          </div>
          
          <table v-else class="table table-striped table-hover">
            <thead>
              <tr>
                <th>关键词</th>
                <th>微博数量</th>
                <th>评论数量</th>
                <th>最近爬取</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="keyword in filteredKeywords" :key="keyword.keyword">
                <td>{{ keyword.keyword }}</td>
                <td>{{ keyword.post_count }}</td>
                <td>{{ keyword.comment_count }}</td>
                <td>{{ formatDate(keyword.last_crawled) }}</td>
                <td>
                  <button class="btn btn-sm btn-danger" @click="confirmDelete(keyword.keyword)">
                    删除数据
                  </button>
                </td>
              </tr>
            </tbody>
          </table>

          <div v-if="!loading && filteredKeywords.length === 0" class="text-center py-3">
            <p class="text-muted">暂无关键词数据</p>
          </div>
        </div>
      </div>

      <!-- 删除确认对话框 -->
      <div v-if="showDeleteConfirm" class="modal fade show" tabindex="-1" style="display: block;">
        <div class="modal-dialog">
          <div class="modal-content">
            <div class="modal-header">
              <h5 class="modal-title">删除确认</h5>
              <button type="button" class="btn-close" @click="showDeleteConfirm = false"></button>
            </div>
            <div class="modal-body">
              <p>确定要删除关键词 <strong>{{ keywordToDelete }}</strong> 的所有相关微博和评论数据吗？</p>
              <p class="text-danger">此操作不可恢复！</p>
            </div>
            <div class="modal-footer">
              <button type="button" class="btn btn-secondary" @click="showDeleteConfirm = false">取消</button>
              <button type="button" class="btn btn-danger" @click="deleteKeywordData">确认删除</button>
            </div>
          </div>
        </div>
      </div>
      <div v-if="showDeleteConfirm" class="modal-backdrop fade show"></div>
    </div>
  </div>
</template>

<script>
import axios from 'axios'

export default {
  data() {
    return {
      keywordStats: {
        total: 0,
        posts: 0,
        comments: 0
      },
      keywords: [],
      filteredKeywords: [],
      searchKeyword: '',
      loading: false,
      showDeleteConfirm: false,
      keywordToDelete: '',
      isDeleting: false,
      currentUser: '',
      isAuthenticated: false
    }
  },
  
  methods: {
    async checkAuth() {
      try {
        const res = await axios.get('/api/auth-status')
        this.isAuthenticated = res.data.authenticated
        this.currentUser = res.data.username
      } catch (error) {
        console.error('认证检查失败:', error)
      }
    },
    
    async loadKeywords() {
      this.loading = true
      try {
        const res = await axios.get('/api/keywords/stats')
        this.keywords = res.data.keywords
        this.keywordStats = {
          total: res.data.total_keywords,
          posts: res.data.total_posts,
          comments: res.data.total_comments
        }
        this.filterKeywords()
      } catch (error) {
        console.error('加载关键词失败:', error)
      } finally {
        this.loading = false
      }
    },
    
    filterKeywords() {
      if (!this.searchKeyword) {
        this.filteredKeywords = [...this.keywords]
        return
      }
      
      const searchTerm = this.searchKeyword.toLowerCase()
      this.filteredKeywords = this.keywords.filter(
        keyword => keyword.keyword.toLowerCase().includes(searchTerm)
      )
    },
    
    confirmDelete(keyword) {
      this.keywordToDelete = keyword
      this.showDeleteConfirm = true
    },
    
    async deleteKeywordData() {
      if (this.isDeleting) return
      
      this.isDeleting = true
      try {
        await axios.delete(`/api/keywords/${encodeURIComponent(this.keywordToDelete)}`)
        this.keywords = this.keywords.filter(k => k.keyword !== this.keywordToDelete)
        this.filterKeywords()
        
        // 更新统计数据
        const deletedKeyword = this.keywords.find(k => k.keyword === this.keywordToDelete)
        if (deletedKeyword) {
          this.keywordStats.total--
          this.keywordStats.posts -= deletedKeyword.post_count
          this.keywordStats.comments -= deletedKeyword.comment_count
        }
        
        this.showDeleteConfirm = false
        alert('删除成功')
      } catch (error) {
        console.error('删除关键词数据失败:', error)
        alert('删除失败: ' + (error.response?.data?.message || '未知错误'))
      } finally {
        this.isDeleting = false
      }
    },
    
    formatDate(dateStr) {
      if (!dateStr) return '未知'
      const date = new Date(dateStr)
      return date.toLocaleString('zh-CN')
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
    this.loadKeywords()
  }
}
</script>

<style scoped>
.keyword-management {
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
  margin-bottom: 1.5rem;
}

.modal-backdrop {
  position: fixed;
  top: 0;
  left: 0;
  width: 100vw;
  height: 100vh;
  background-color: rgba(0, 0, 0, 0.5);
}
</style> 