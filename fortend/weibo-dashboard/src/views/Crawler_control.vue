<template>
  <div class="crawler-control">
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
      <h2 class="text-center mb-4">爬虫控制界面</h2>

      <!-- 配置表单 -->
      <div class="card mb-4">
        <div class="card-body">
          <h5>修改爬虫配置</h5>
          <form @submit.prevent="saveConfig">
            <div class="row g-3">
              <div class="col-md-6">
                <label class="form-label">关键词（英文逗号分隔）</label>
                <input type="text" class="form-control" v-model="form.keywords" />
              </div>
              <div class="col-md-3">
                <label class="form-label">文章优先级</label>
                <input type="number" class="form-control" v-model.number="form.article_priority" />
              </div>
              <div class="col-md-3">
                <label class="form-label">评论优先级</label>
                <input type="number" class="form-control" v-model.number="form.comment_priority" />
              </div>
            </div>
            <div class="text-center mt-3">
              <button type="submit" class="btn btn-success">保存配置</button>
            </div>
          </form>
        </div>
      </div>

      <!-- Cookie 更新区域 -->
      <div class="card mb-4">
        <div class="card-body">
          <h5>更新微博登录Cookie</h5>
          <form @submit.prevent="updateCookie">
            <div class="row g-3">
              <div class="col-md-6">
                <label class="form-label">SUB</label>
                <input type="text" class="form-control" v-model="cookieForm.SUB" />
              </div>
              <div class="col-md-6">
                <label class="form-label">SUBP</label>
                <input type="text" class="form-control" v-model="cookieForm.SUBP" />
              </div>
            </div>
            <div class="text-center mt-3">
              <button class="btn btn-warning" type="submit">更新Cookie</button>
            </div>
          </form>
        </div>
      </div>

      <!-- 爬虫控制 -->
      <div class="card mb-4">
        <div class="alert alert-info text-center m-0">
          <h5>
            当前爬虫状态：
            <span class="badge" :class="statusBadgeClass">{{ spiderStatusText }}</span>
          </h5>
        </div>
        <div class="card-body text-center">
          <h5>控制爬虫</h5>
          <button class="btn btn-primary m-2" @click="startSpider">启动爬虫</button>
          <button class="btn btn-danger m-2" @click="stopSpider">停止爬虫</button>
          <button class="btn btn-warning m-2" @click="forceStopSpider">强制停止所有爬虫</button>

          <!-- 进度条 -->
          <h6 class="mt-4">爬取进度：</h6>
          <div class="progress">
            <div class="progress-bar progress-bar-striped progress-bar-animated"
                role="progressbar"
                :style="{ width: progress + '%' }">
              {{ progressText }}
            </div>
          </div>

          <!-- 日志显示 -->
          <h6 class="mt-4">爬虫实时日志：</h6>
          <div class="log-box">
            <pre class="m-0">{{ logContent }}</pre>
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
      cookieForm: {
        SUB: '',
        SUBP: ''
      },
      spiderStatus: 'unknown',
      logContent: '',
      progress: 0,
      currentKeyword: '',
      currentUser: '',
      isAuthenticated: false,
      form: {
        keywords: '',
        article_priority: 0,
        comment_priority: 0
      }
    }
  },
  computed: {
    spiderStatusText() {
      const map = { running: '运行中', finished: '已完成', stopped: '已停止', unknown: '未知' }
      return map[this.spiderStatus] || '未知'
    },
    statusBadgeClass() {
      return {
        'bg-success': this.spiderStatus === 'running',
        'bg-primary': this.spiderStatus === 'finished',
        'bg-danger': this.spiderStatus === 'stopped',
        'bg-secondary': this.spiderStatus === 'unknown'
      }
    },
    progressText() {
      return this.currentKeyword ? `${this.currentKeyword} ${this.progress}%` : `${this.progress}%`
    }
  },

  methods: {
    async loadStatus() {
      try {
        const res = await axios.get('/api/spider/status')
        const data = res.data
        this.spiderStatus = data.spider_status.status
        const config = data.config
        this.form.keywords = (config.keywords || []).join(',')
        this.form.article_priority = config.article_priority || 0
        this.form.comment_priority = config.comment_priority || 0
      } catch (error) {
        console.error('加载爬虫状态失败:', error)
        this.spiderStatus = 'unknown'
      }
    },
    async updateCookie() {
      if (!this.cookieForm.SUB || !this.cookieForm.SUBP) {
        alert('请填写完整的 SUB 和 SUBP')
        return
      }
      try {
        await axios.post('/api/update-cookie', {
          SUB: this.cookieForm.SUB,
          SUBP: this.cookieForm.SUBP
        })
        alert('Cookie 更新成功')
      } catch (error) {
        alert('Cookie 更新失败')
        console.error(error)
      }
    },

    async saveConfig() {
      try {
        // 检查输入的有效性
        if (!this.form.keywords.trim()) {
          alert('请至少输入一个关键词')
          return
        }
        
        // 准备配置数据
        const payload = {
          keywords: this.form.keywords.split(',').map(k => k.trim()).filter(k => k),
          article_priority: parseInt(this.form.article_priority) || 0,
          comment_priority: parseInt(this.form.comment_priority) || 0,
          subcomment_priority: parseInt(this.form.comment_priority) || 0 // 设置为与评论优先级相同
        }
        
        console.log('保存配置:', payload)
        
        // 发送请求保存配置
        const res = await axios.put('/api/spider/config', payload)
        
        if (res.data.status === 'success') {
          alert('配置保存成功')
          // 重新加载配置以确认已保存
          setTimeout(() => {
            this.loadStatus()
          }, 500)
        } else {
          alert(`保存失败: ${res.data.message || '未知错误'}`)
        }
      } catch (error) {
        console.error('保存配置失败:', error)
        alert('保存失败: ' + (error.response?.data?.message || '未知错误'))
      }
    },
    async startSpider() {
      try {
        const res = await axios.post('/api/spider/control', {
          action: 'start'
        })
        this.spiderStatus = 'running' // 立即更新状态
        alert('启动成功')
        this.loadStatus()
        // 启动后立即加载日志
        setTimeout(() => {
          this.fetchLog()
        }, 1000)
      } catch (error) {
        alert('启动失败: ' + (error.response?.data?.message || '未知错误'))
      }
    },
    async stopSpider() {
      if (confirm('确定要停止爬虫吗？')) {
        try {
          await axios.post('/api/spider/control', { action: 'stop' })
          this.spiderStatus = 'stopped' // 立即更新状态
          alert('已停止')
          this.loadStatus()
        } catch (error) {
          alert('停止失败: ' + (error.response?.data?.message || '未知错误'))
        }
      }
    },
    async forceStopSpider() {
      if (confirm('确定要强制停止所有爬虫进程吗？这将终止所有相关的Python进程！')) {
        try {
          await axios.post('/api/spider/control', { action: 'force_stop' })
          this.spiderStatus = 'stopped' // 立即更新状态
          alert('已强制停止所有爬虫进程')
          this.loadStatus()
          // 强制停止后立即刷新日志
          setTimeout(() => {
            this.fetchLog()
          }, 1000)
        } catch (error) {
          alert('强制停止失败: ' + (error.response?.data?.message || '未知错误'))
        }
      }
    },
    async fetchLog() {
      try {
        const res = await axios.get('/api/get_log')
        this.logContent = res.data
        // 自动滚动到日志底部
        const logBox = this.$el.querySelector('.log-box')
        if (logBox) {
          logBox.scrollTop = logBox.scrollHeight
        }
      } catch (error) {
        console.error('日志加载失败:', error)
        this.logContent = '日志加载失败: ' + (error.response?.data || '未知错误')
      }
    },
    async fetchProgress() {
      try {
        const res = await axios.get('/api/get_progress')
        const data = res.data
        if (Object.keys(data).length) {
          const keyword = Object.keys(data)[0]
          const info = data[keyword]
          this.currentKeyword = keyword
          if (info.total_pages > 0) {
            this.progress = Math.round((info.current_page / info.total_pages) * 100)
          }
        } else {
          this.progress = 0
          this.currentKeyword = ''
        }
      } catch {
        this.progress = 0
      }
    },
    async checkAuth() {
      try {
        const res = await axios.get('/api/auth-status')
        this.isAuthenticated = res.data.authenticated
        this.currentUser = res.data.username
      } catch (error) {
        console.error('认证检查失败:', error)
      }
    },
    async logout() {
      try {
        await axios.post('/api/logout')
        this.$router.push('/')
      } catch (error) {
        console.error('退出登录失败:', error)
      }
    },
    async checkSpiderAlive() {
      try {
        const res = await axios.get('/api/check_spider_alive')
        // 如果状态不一致，只更新爬虫状态，不重新加载配置
        if (!res.data.consistent) {
          this.updateSpiderStatus(res.data.status)
          console.log('爬虫状态不一致，已更新状态:', res.data.status)
        }
      } catch (error) {
        console.error('检查爬虫存活状态失败:', error)
      }
    },
    
    // 只更新爬虫状态，不重新加载配置
    updateSpiderStatus(status) {
      this.spiderStatus = status || 'unknown'
    },

    // 加载Cookie配置
    async loadCookieConfig() {
      try {
        // 使用一个特殊的API来获取当前cookie配置
        const res = await axios.get('/api/get_cookie_config')
        if (res.data && res.data.SUB && res.data.SUBP) {
          this.cookieForm.SUB = res.data.SUB
          this.cookieForm.SUBP = res.data.SUBP
          console.log('Cookie配置已加载')
        }
      } catch (error) {
        console.error('加载Cookie配置失败:', error)
      }
    }
  },
  mounted() {
    this.checkAuth()
    this.loadStatus()
    this.fetchLog()
    this.fetchProgress()
    this.loadCookieConfig()
    
    // 修改定时更新：不再频繁更新配置，只更新日志和进度
    setInterval(this.fetchLog, 2000)    // 每2秒更新日志
    setInterval(this.fetchProgress, 3000)  // 每3秒更新进度
    setInterval(this.checkSpiderAlive, 5000)  // 每5秒检查爬虫状态一致性
  }
}
</script>

<style scoped>
.crawler-control {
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

.log-box {
  height: 300px;
  overflow-y: auto;
  background: #f8f9fa;
  border: 1px solid #ccc;
  padding: 10px;
  border-radius: 6px;
}

.progress {
  height: 30px;
}
</style>
