<template>
  <div class="admin-management">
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
      <h2 class="text-center mb-4">管理员管理</h2>

      <!-- 添加管理员表单 -->
      <form @submit.prevent="addAdmin" class="card mb-4 p-4">
        <div class="row g-3">
          <div class="col-md-5">
            <input type="text" class="form-control" v-model="newAdmin.username" placeholder="新管理员用户名" required />
          </div>
          <div class="col-md-5">
            <input type="password" class="form-control" v-model="newAdmin.password" placeholder="密码" required />
          </div>
          <div class="col-md-2">
            <button class="btn btn-success w-100" type="submit" :disabled="!isAdmin">
              {{ isAdding ? '添加中...' : '添加管理员' }}
            </button>
          </div>
        </div>
        <div v-if="errorMessage" class="text-danger mt-2">{{ errorMessage }}</div>
      </form>

      <!-- 管理员列表 -->
      <h4>当前管理员列表</h4>
      <ul class="list-group mt-3">
        <li v-for="admin in admins" :key="admin.id" class="list-group-item d-flex justify-content-between align-items-center">
          {{ admin.username }}
          <div v-if="admin.username !== 'admin'">
            <button class="btn btn-danger btn-sm" @click="deleteAdmin(admin.id)" :disabled="!isAdmin">
              删除
            </button>
          </div>
          <span v-else class="badge bg-secondary">保护中</span>
        </li>
      </ul>
    </div>
  </div>
</template>

<script>
import axios from 'axios'
export default {
  data() {
    return {
      admins: [],
      newAdmin: {
        username: '',
        password: ''
      },
      isAuthenticated: false,
      currentUser: '',
      isAdmin: false,
      isAdding: false,
      errorMessage: ''
    }
  },
  mounted() {
    this.checkAuthStatus()
    this.loadAdmins()
  },

  methods: {
    async checkAuthStatus() {
      try {
        const res = await axios.get('/api/auth-status')
        this.isAuthenticated = res.data.authenticated
        this.currentUser = res.data.username
        this.isAdmin = res.data.isAdmin
      } catch (error) {
        console.error('认证检查失败:', error)
      }
    },
    async loadAdmins() {
      try {
        const res = await axios.get('/api/admins')
        this.admins = res.data
      } catch (error) {
        console.error('加载管理员列表失败:', error)
      }
    },
    async addAdmin() {
      if (!this.isAdmin) return

      this.isAdding = true
      this.errorMessage = ''

      try {
        const res = await axios.post('/api/admins', this.newAdmin)
        if (res.data.status === 'success') {
          this.newAdmin = { username: '', password: '' }
          this.loadAdmins()
        } else {
          this.errorMessage = res.data.message
        }
      } catch (error) {
        this.errorMessage = '添加失败'
      } finally {
        this.isAdding = false
      }
    },
    async deleteAdmin(adminId) {
      if (!confirm('确定要删除该管理员？')) return
      if (!this.isAdmin) return

      try {
        await axios.delete(`/api/admins/${adminId}`)
        this.loadAdmins()
      } catch (error) {
        alert('删除失败')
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
.admin-management {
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

.list-group-item {
  transition: background-color 0.2s;
}

.list-group-item:hover {
  background-color: #f8f9fa;
}

.btn:disabled {
  opacity: 0.65;
  cursor: not-allowed;
}

.text-danger {
  color: #dc3545 !important;
}
</style>
