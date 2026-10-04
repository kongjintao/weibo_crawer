<template>
  <div class="wordcloud-analysis">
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
      <h2 class="text-center mb-4">微博热门事件词云分析</h2>

      <!-- 日期筛选表单 -->
      <div class="card mb-4 p-4">
        <h5 class="card-title mb-3">生成词云图</h5>
        <div class="row g-3 align-items-end">
          <div class="col-md-4">
            <label class="form-label">选择日期</label>
            <input type="date" class="form-control" v-model="filterDate" />
          </div>
          <div class="col-md-4">
            <button class="btn btn-primary w-100" @click="generateWordcloud" :disabled="isGenerating">
              {{ isGenerating ? '生成中...' : '生成词云' }}
            </button>
          </div>
          <div class="col-md-4">
            <button class="btn btn-info w-100" @click="loadWordcloudRecords">
              刷新词云记录
            </button>
          </div>
        </div>
      </div>

      <!-- 生成结果 -->
      <div v-if="generateResult" class="alert" :class="generateResult.success ? 'alert-success' : 'alert-danger'">
        {{ generateResult.message }}
      </div>

      <!-- 操作反馈提示 -->
      <div v-if="operationResult" class="alert mt-3" :class="operationResult.success ? 'alert-success' : 'alert-danger'">
        {{ operationResult.message }}
      </div>

      <!-- 历史词云记录 -->
      <h4 class="mt-5 mb-3">历史词云图</h4>

      <div v-if="loading" class="text-center py-5">
        <div class="spinner-border text-primary" role="status">
          <span class="visually-hidden">Loading...</span>
        </div>
        <p class="mt-2">加载中...</p>
      </div>

      <div v-else-if="wordcloudRecords.length === 0" class="text-center py-5">
        <p class="text-muted">暂无词云记录</p>
      </div>

      <div v-else class="row g-4">
        <div v-for="record in wordcloudRecords" :key="record.id" class="col-md-6">
          <div class="card h-100">
            <img :src="getImageUrl(record.image_path)" class="card-img-top" alt="词云图" />
            <div class="card-body">
              <h5 class="card-title">事件词云</h5>
              <p class="card-text">
                <strong>筛选日期:</strong> {{ formatDate(record.filter_date) }}<br>
                <strong>创建时间:</strong> {{ record.created_at }}<br>
                <strong>事件数量:</strong> {{ record.event_count }}
              </p>
              <div class="d-grid mt-3">
                <button class="btn btn-sm btn-danger" @click="confirmDelete(record)" 
                        :disabled="isDeleting && deletingId === record.id">
                  {{ isDeleting && deletingId === record.id ? '删除中...' : '删除词云' }}
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 删除确认对话框 -->
    <div class="modal fade" id="deleteConfirmModal" tabindex="-1" ref="deleteConfirmModal">
      <div class="modal-dialog">
        <div class="modal-content">
          <div class="modal-header">
            <h5 class="modal-title">确认删除</h5>
            <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Close"></button>
          </div>
          <div class="modal-body">
            <p>确定要删除这个词云记录吗？此操作不可撤销。</p>
            <p v-if="recordToDelete">
              <strong>筛选日期:</strong> {{ formatDate(recordToDelete.filter_date) }}<br>
              <strong>创建时间:</strong> {{ recordToDelete.created_at }}
            </p>
          </div>
          <div class="modal-footer">
            <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">取消</button>
            <button type="button" class="btn btn-danger" @click="deleteWordcloud">确认删除</button>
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
      filterDate: new Date().toISOString().split('T')[0], // 默认今天
      wordcloudRecords: [],
      loading: false,
      isGenerating: false,
      generateResult: null,
      currentUser: '',
      isAuthenticated: false,
      isDeleting: false,
      deletingId: null,
      recordToDelete: null,
      operationResult: null,
      deleteModal: null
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
    
    async loadWordcloudRecords() {
      this.loading = true
      try {
        const res = await axios.get('/api/wordcloud/records')
        this.wordcloudRecords = res.data
      } catch (error) {
        console.error('加载词云记录失败:', error)
      } finally {
        this.loading = false
      }
    },

    async generateWordcloud() {
      if (!this.filterDate) {
        this.generateResult = {
          success: false,
          message: '请选择日期'
        }
        return
      }

      this.isGenerating = true
      this.generateResult = null

      try {
        const res = await axios.post('/api/wordcloud/generate', {
          date: this.filterDate
        })

        this.generateResult = {
          success: true,
          message: '词云生成成功'
        }

        // 刷新记录
        await this.loadWordcloudRecords()
      } catch (error) {
        console.error('生成词云失败:', error)
        this.generateResult = {
          success: false,
          message: error.response?.data?.message || '生成词云失败'
        }
      } finally {
        this.isGenerating = false
      }
    },

    confirmDelete(record) {
      this.recordToDelete = record
      // 使用Bootstrap 5 modal
      if (!this.deleteModal) {
        import('bootstrap/js/dist/modal').then(modal => {
          this.deleteModal = new modal.default(this.$refs.deleteConfirmModal)
          this.deleteModal.show()
        })
      } else {
        this.deleteModal.show()
      }
    },

    async deleteWordcloud() {
      if (!this.recordToDelete) return

      this.isDeleting = true
      this.deletingId = this.recordToDelete.id

      try {
        const res = await axios.delete(`/api/wordcloud/delete/${this.recordToDelete.id}`)
        
        // 隐藏对话框
        this.deleteModal.hide()
        
        // 显示操作结果
        this.operationResult = {
          success: true,
          message: res.data.message || '词云删除成功'
        }
        
        // 从列表中移除已删除的记录
        this.wordcloudRecords = this.wordcloudRecords.filter(r => r.id !== this.recordToDelete.id)
        
        // 3秒后隐藏操作结果提示
        setTimeout(() => {
          this.operationResult = null
        }, 3000)
      } catch (error) {
        console.error('删除词云失败:', error)
        
        // 隐藏对话框
        this.deleteModal.hide()
        
        // 显示错误信息
        this.operationResult = {
          success: false,
          message: error.response?.data?.message || '删除词云失败'
        }
      } finally {
        this.isDeleting = false
        this.deletingId = null
        this.recordToDelete = null
      }
    },

    formatDate(dateStr) {
      const date = new Date(dateStr)
      return date.toLocaleDateString('zh-CN')
    },
    
    getImageUrl(imagePath) {
      // 检查路径是否已经包含完整URL
      if (imagePath.startsWith('http')) {
        return imagePath
      }
      
      // 从src/assets目录读取图片，而不是public目录
      // 使用require动态导入src/assets目录下的图片
      try {
        return require(`@/assets/${imagePath}`)
      } catch (error) {
        console.error(`无法加载图片: ${imagePath}`, error)
        return '' // 返回空字符串或默认图片路径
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
    this.loadWordcloudRecords()
  }
}
</script>

<style scoped>
.wordcloud-analysis {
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

.card-img-top {
  border-top-left-radius: 10px;
  border-top-right-radius: 10px;
  max-height: 300px;
  object-fit: contain;
  background-color: #f8f9fa;
}
</style> 