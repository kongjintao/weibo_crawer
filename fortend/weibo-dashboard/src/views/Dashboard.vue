<template>
  <div class="dashboard-page">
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

    <!-- 页面主体 -->
    <div class="container mt-4">
      <h2 class="mb-4 text-center">微博爬虫后台管理</h2>

      <!-- 爬取数量展示 -->
      <div class="card">
        <div class="card-body text-center">
          <h5>关键词爬取文章数</h5>
          <ul v-if="postCounts" class="list-group">
            <li v-for="(count, keyword) in postCounts" :key="keyword" class="list-group-item d-flex justify-content-between align-items-center">
              {{ keyword }}
              <span class="badge bg-primary rounded-pill">{{ count }} 篇</span>
            </li>
          </ul>
          <p v-else>暂无爬取数据。</p>
        </div>
      </div>

      <!-- 图表生成部分 -->
      <div class="row">
        <div class="col-md-6">
          <div class="card">
            <div class="card-header">生成热度分析图</div>
            <div class="card-body text-center">
              <button class="btn btn-primary m-2 w-100" @click="generateHotness">生成热度分析图</button>
            </div>
          </div>
        </div>

        <div class="col-md-6">
          <div class="card">
            <div class="card-header">生成情感分析图</div>
            <div class="card-body text-center">
              <div class="input-group mb-3 mt-3">
                <select class="form-select" v-model="selectedKeyword">
                  <option value="">选择关键词进行情感分析</option>
                  <option v-for="kw in keywords" :key="kw" :value="kw">{{ kw }}</option>
                </select>
                <button class="btn btn-success w-100" @click="generateSentiment" :disabled="isGenerating">
                  {{ isGenerating ? '生成中...' : '生成情感分析图' }}
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 图片展示 -->
      <div class="row mt-4">
        <div class="col-md-6">
          <div class="card">
            <div class="card-body text-center">
              <h5>微博热度分析</h5>
              <img :src="hotnessImageUrl" class="img-fluid rounded" alt="热度图">
            </div>
          </div>
        </div>
        <div class="col-md-6">
          <div class="card">
            <div class="card-body text-center">
              <h5>微博情感分布</h5>
              <img :src="sentimentImageUrl" class="img-fluid rounded" alt="情感图">
            </div>
          </div>
        </div>
      </div>

      <!-- 情感评论展示 -->
      <div class="row mt-4" v-if="topComments && (topComments.positive.length > 0 || topComments.negative.length > 0)">
        <!-- 积极评论分析结果 -->
        <div class="col-md-6" v-if="topComments.positive_analysis && topComments.positive_analysis.main_reasons">
          <div class="card mb-4">
            <div class="card-header bg-success text-white">
              <h5 class="mb-0">积极评论整体分析</h5>
            </div>
            <div class="card-body">
              <h6 class="fw-bold">主要积极情感原因：</h6>
              <ol>
                <li v-for="(reason, index) in topComments.positive_analysis.main_reasons" :key="'pr-'+index">
                  {{ reason }}
                </li>
              </ol>
              <div v-if="topComments.positive_analysis.content_relevance">
                <h6 class="fw-bold mt-3">内容相关性分析：</h6>
                <p>{{ topComments.positive_analysis.content_relevance }}</p>
              </div>
            </div>
          </div>
        </div>
        
        <!-- 消极评论分析结果 -->
        <div class="col-md-6" v-if="topComments.negative_analysis && topComments.negative_analysis.main_reasons">
          <div class="card mb-4">
            <div class="card-header bg-danger text-white">
              <h5 class="mb-0">消极评论整体分析</h5>
            </div>
            <div class="card-body">
              <h6 class="fw-bold">主要消极情感原因：</h6>
              <ol>
                <li v-for="(reason, index) in topComments.negative_analysis.main_reasons" :key="'nr-'+index">
                  {{ reason }}
                </li>
              </ol>
              <div v-if="topComments.negative_analysis.content_relevance">
                <h6 class="fw-bold mt-3">内容相关性分析：</h6>
                <p>{{ topComments.negative_analysis.content_relevance }}</p>
              </div>
            </div>
          </div>
        </div>
        
        <div class="col-md-6">
          <div class="card">
            <div class="card-header bg-success text-white">
              <h5 class="mb-0">最积极评论（所有得分高的评论）</h5>
            </div>
            <div class="card-body">
              <div v-if="!topComments.positive || topComments.positive.length === 0" class="text-center py-3">
                <p class="text-muted">暂无积极评论数据</p>
              </div>
              <div v-else>
                <div class="alert alert-success mb-3">
                  已筛选出 <strong>{{ positiveTotal }}</strong> 条积极评论，包括所有分数相同的评论。
                  <div class="mt-2">
                    每页显示:
                    <select v-model="pageSize" class="form-select form-select-sm d-inline-block w-auto ms-2">
                      <option :value="10">10条</option>
                      <option :value="20">20条</option>
                      <option :value="50">50条</option>
                      <option :value="100">100条</option>
                    </select>
                  </div>
                </div>
                <div class="comment-list">
                  <div v-for="(comment, index) in paginatedPositiveComments" :key="'pos-'+comment.id" class="comment-item mb-3 p-3">
                    <div class="d-flex justify-content-between">
                      <div class="user fw-bold">{{ comment.user }}</div>
                      <div class="score">
                        <span class="badge bg-success">情感得分: {{ (comment.score * 100).toFixed(2) }}%</span>
                      </div>
                    </div>
                    <div class="content mt-2" v-html="formatCommentText(comment.content)"></div>
                  </div>
                </div>
                <div class="text-center mt-3">
                  <button class="btn btn-secondary" @click="previousPositivePage" :disabled="positivePage === 1">上一页</button>
                  <span class="mx-2">第 {{ positivePage }} 页，共 {{ positivePageCount }} 页 (共{{ positiveTotal }}条评论)</span>
                  <button class="btn btn-secondary" @click="nextPositivePage" :disabled="positivePage === positivePageCount">下一页</button>
                </div>
              </div>
            </div>
          </div>
        </div>
        <div class="col-md-6">
          <div class="card">
            <div class="card-header bg-danger text-white">
              <h5 class="mb-0">最消极评论（所有得分低的评论）</h5>
            </div>
            <div class="card-body">
              <div v-if="!topComments.negative || topComments.negative.length === 0" class="text-center py-3">
                <p class="text-muted">暂无消极评论数据</p>
              </div>
              <div v-else>
                <div class="alert alert-danger mb-3">
                  已筛选出 <strong>{{ negativeTotal }}</strong> 条消极评论，包括所有分数相同的评论。
                  <div class="mt-2">
                    每页显示:
                    <select v-model="pageSize" class="form-select form-select-sm d-inline-block w-auto ms-2">
                      <option :value="10">10条</option>
                      <option :value="20">20条</option>
                      <option :value="50">50条</option>
                      <option :value="100">100条</option>
                    </select>
                  </div>
                </div>
                <div class="comment-list">
                  <div v-for="(comment, index) in paginatedNegativeComments" :key="'neg-'+comment.id" class="comment-item mb-3 p-3">
                    <div class="d-flex justify-content-between">
                      <div class="user fw-bold">{{ comment.user }}</div>
                      <div class="score">
                        <span class="badge bg-danger">情感得分: {{ (comment.score * 100).toFixed(2) }}%</span>
                      </div>
                    </div>
                    <div class="content mt-2" v-html="formatCommentText(comment.content)"></div>
                  </div>
                </div>
                <div class="text-center mt-3">
                  <button class="btn btn-secondary" @click="previousNegativePage" :disabled="negativePage === 1">上一页</button>
                  <span class="mx-2">第 {{ negativePage }} 页，共 {{ negativePageCount }} 页 (共{{ negativeTotal }}条评论)</span>
                  <button class="btn btn-secondary" @click="nextNegativePage" :disabled="negativePage === negativePageCount">下一页</button>
                </div>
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
import hotnessImage from '@/assets/hotness.png'
import sentimentImage from '@/assets/sentiment_pie.png'
export default {
  data() {
    return {
      postCounts: null,
      keywords: [],
      selectedKeyword: '',
      isAuthenticated: false,
      currentUser: '',
      timestamp: Date.now(),
      sentimentImageName: 'sentiment_pie.png',
      topComments: null,
      isGenerating: false,
      positivePage: 1,
      negativePage: 1,
      pageSize: 10
    }
  },
  computed: {
    hotnessImageUrl() {
      return `${hotnessImage}?v=${this.timestamp}`
    },
    sentimentImageUrl() {
      return `${sentimentImage}?v=${this.timestamp}`
    },
    paginatedPositiveComments() {
      if (!this.topComments || !this.topComments.positive) return [];
      const start = (this.positivePage - 1) * this.pageSize;
      const end = start + this.pageSize;
      return this.topComments.positive.slice(start, end);
    },
    paginatedNegativeComments() {
      if (!this.topComments || !this.topComments.negative) return [];
      const start = (this.negativePage - 1) * this.pageSize;
      const end = start + this.pageSize;
      return this.topComments.negative.slice(start, end);
    },
    positiveTotal() {
      return this.topComments && this.topComments.positive ? this.topComments.positive.length : 0;
    },
    negativeTotal() {
      return this.topComments && this.topComments.negative ? this.topComments.negative.length : 0;
    },
    positivePageCount() {
      return Math.ceil(this.positiveTotal / this.pageSize);
    },
    negativePageCount() {
      return Math.ceil(this.negativeTotal / this.pageSize);
    }
  },

  methods: {
    async loadData() {
      try {
        const auth = await axios.get('/api/auth-status', { withCredentials: true })
        this.isAuthenticated = auth.data.authenticated
        this.currentUser = auth.data.username

        const postRes = await axios.get('/api/post-counts', { withCredentials: true })
        this.postCounts = postRes.data

        const kwRes = await axios.get('/api/keywords', { withCredentials: true })
        this.keywords = kwRes.data
      } catch (err) {
        console.error('加载数据失败', err)
      }
    },
    async generateHotness() {
      try {
        await axios.post('/api/generate-hotness', {}, { withCredentials: true })
        alert('✅ 热度图生成成功')
        this.timestamp = Date.now()
      } catch (err) {
        alert('❌ 热度图生成失败')
      }
    },
    async generateSentiment() {
      if (!this.selectedKeyword) return alert('⚠️ 请选择一个关键词！')
      
      this.isGenerating = true
      
      try {
        const response = await axios.post('/api/generate-sentiment', {
          keyword: this.selectedKeyword
        }, {
          headers: { 'Content-Type': 'application/json' },
          withCredentials: true
        })
        
        if (response.data) {
          if (response.data.image) {
            this.sentimentImageName = response.data.image
          }
          
          // 设置最积极和最消极的评论
          if (response.data.top_comments) {
            console.log("收到评论数据:", response.data.top_comments);
            this.topComments = response.data.top_comments;
            
            // 检查是否有积极评论
            if (this.topComments.positive && this.topComments.positive.length > 0) {
              console.log("积极评论示例:", this.topComments.positive[0]);
            }
            
            // 检查是否有消极评论
            if (this.topComments.negative && this.topComments.negative.length > 0) {
              console.log("消极评论示例:", this.topComments.negative[0]);
            }
          } else {
            console.warn("响应中没有top_comments字段");
          }
        }
        
        this.timestamp = Date.now()
        alert('✅ 情感分析生成成功')
      } catch (err) {
        console.error('情感分析生成失败', err)
        alert('❌ 情感分析生成失败')
      } finally {
        this.isGenerating = false
      }
    },
    async logout() {
      await axios.post('/api/logout', {}, { withCredentials: true })
      this.$router.push('/')
    },
    formatCommentText(text) {
      if (!text || !text.trim()) {
        return '<span class="text-muted">【该评论仅包含表情符号】</span>';
      }
      
      // 将HTML标签转义，防止XSS攻击
      let escaped = text
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
      
      // 将URL转换为可点击的链接
      escaped = escaped.replace(
        /(https?:\/\/[^\s]+)/g, 
        '<a href="$1" target="_blank" rel="noopener noreferrer">$1</a>'
      );
      
      // 将换行符转换为<br>标签
      escaped = escaped.replace(/\n/g, '<br>');
      
      return escaped;
    },
    previousPositivePage() {
      if (this.positivePage > 1) {
        this.positivePage--;
      }
    },
    nextPositivePage() {
      if (this.positivePage < this.positivePageCount) {
        this.positivePage++;
      }
    },
    previousNegativePage() {
      if (this.negativePage > 1) {
        this.negativePage--;
      }
    },
    nextNegativePage() {
      if (this.negativePage < this.negativePageCount) {
        this.negativePage++;
      }
    }
  },
  watch: {
    pageSize(newValue, oldValue) {
      // 当页面大小变化时，重置页码到第一页
      this.positivePage = 1;
      this.negativePage = 1;
    }
  },
  mounted() {
    this.loadData()
  }
}
</script>

<style scoped>
body {
  background-color: #f8f9fa;
}
.card {
  margin-bottom: 20px;
  border-radius: 10px;
}
.card-body {
  padding: 30px;
}
.badge {
  font-size: 1.2rem;
}
.card-header {
  font-size: 1.5rem;
  font-weight: bold;
}
.nav-item a {
  font-size: 1.1rem;
}
.input-group {
  margin-top: 20px;
}
.comment-item {
  border-radius: 8px;
  background-color: #f9f9f9;
  box-shadow: 0 1px 3px rgba(0,0,0,0.1);
}
.comment-item .content {
  white-space: pre-line;
  word-break: break-word;
}
.comment-item .user {
  color: #444;
}
.comment-list {
  max-height: 600px;
  overflow-y: auto;
  border: 1px solid #e9ecef;
  border-radius: 8px;
  padding: 10px;
}
</style>
