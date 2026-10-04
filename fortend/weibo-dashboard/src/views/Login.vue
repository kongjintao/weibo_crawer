<template>
  <div class="login-container">
    <form class="login-card" @submit.prevent="handleLogin">
      <h2>管理员登录</h2>
      <div v-if="errorMsg" class="error-msg">{{ errorMsg }}</div>
      <input
        type="text"
        v-model="form.username"
        placeholder="用户名"
        required
      >
      <input
        type="password"
        v-model="form.password"
        placeholder="密码"
        required
      >
      <button
        type="submit"
        :disabled="isSubmitting"
      >
        {{ isSubmitting ? '登录中...' : '登录' }}
      </button>
      <div class="footer">© 2025 微博爬虫管理系统</div>
    </form>
  </div>
</template>

<script>
import axios from 'axios'

export default {
  data() {
    return {
      form: {
        username: '',
        password: ''
      },
      errorMsg: '',
      isSubmitting: false
    }
  },
  methods: {
  async handleLogin() {
  try {
    this.isSubmitting = true
    this.errorMsg = ''

    const response = await axios.post('http://localhost:5000/api/login', {
      username: this.form.username,
      password: this.form.password
    }, {
      headers: {
        'Content-Type': 'application/json'
      }
    })

    // 登录成功后跳转
    if (response.data.status === 'success') {
      this.$router.push('/dashboard')
    } else {
      this.errorMsg = response.data.message || '登录失败'
    }

  } catch (error) {
    console.error('登录失败:', error)
    this.errorMsg = error.response?.data?.message || error.message || '登录失败'
  } finally {
    this.isSubmitting = false
  }
}

}

}
</script>

<style scoped>
.login-container {
  font-family: "Microsoft YaHei", sans-serif;
  background: #f2f5f9;
  display: flex;
  justify-content: center;
  align-items: center;
  min-height: 100vh;
  padding: 20px;
}

.login-card {
  background-color: #fff;
  padding: 40px 30px;
  border-radius: 12px;
  box-shadow: 0 8px 20px rgba(0, 0, 0, 0.1);
  width: 100%;
  max-width: 360px;
  text-align: center;
}

.login-card h2 {
  margin-bottom: 20px;
  color: #333;
}

.login-card input[type="text"],
.login-card input[type="password"] {
  width: 100%;
  padding: 12px 14px;
  margin: 10px 0 20px;
  border: 1px solid #ddd;
  border-radius: 8px;
  font-size: 14px;
  transition: border-color 0.3s ease;
}

.login-card input:focus {
  border-color: #007bff;
  outline: none;
}

.login-card button {
  background-color: #007bff;
  color: white;
  border: none;
  padding: 12px;
  width: 100%;
  border-radius: 8px;
  font-size: 15px;
  cursor: pointer;
  transition: 0.3s;
}

.login-card button:hover:not(:disabled) {
  background-color: #0056b3;
}

.login-card button:disabled {
  background-color: #6c757d;
  cursor: not-allowed;
}

.error-msg {
  color: #dc3545;
  margin-bottom: 15px;
  font-size: 14px;
}

.footer {
  margin-top: 20px;
  font-size: 13px;
  color: #aaa;
}
</style>