# Weibo_Crawer · 微博评论采集与情感分析系统

按关键词采集微博正文、一级评论与二级回复，存储到 MySQL，并通过 SnowNLP 与 DeepSeek 完成情感打分与成因分析，最终以热度图、情感饼图、词云的形式在 Vue3 管理后台中可视化呈现。

![Dashboard](screenshots/dashboard.png)

## 功能特性

- 🔍 **三层深度采集**：微博正文 / 一级评论 / 二级回复，优先级可调，支持断点续爬
- 🔥 **热门事件专项采集**：独立爬虫通道跟踪热点事件
- ⚙️ **后台热更新管控**：关键词、微博 Cookie、代理与爬虫参数在线更新，无需重启
- 😀 **情感分析双引擎**：SnowNLP 本地打分 + DeepSeek API 积极/消极成因解读
- 📊 **多维可视化**：热度分析图、情感分布饼图、jieba + wordcloud 词云
- 🛡️ **完整管理后台**：数据管理 / 删除 / 筛选，管理员账号体系

## 技术栈

| 层级 | 技术 |
| --- | --- |
| 前端 | Vue 3 · Vue Router 4 · Element Plus · Bootstrap 5 · Axios · Vue CLI 5 |
| 后端 | Flask · Flask-Login · Flask-CORS · PyMySQL |
| 爬虫 | Scrapy · fake-useragent · scrapy-user-agents |
| 数据库 | MySQL 5.7 / 8.0 |
| 分析 | SnowNLP · DeepSeek API · jieba · wordcloud · pandas · matplotlib |

## 环境要求

- Python **3.9+**
- Node.js **16+**（前端）
- MySQL 5.7 / 8.0
- 可用的微博账号 Cookie（`SUB` / `SUBP`）
- 可选：DeepSeek API Key（不配置时 SnowNLP 基础情感分析仍可用）

## 依赖安装

后端 Python 依赖（完整版本要求见 `requirements.txt`）：

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # Linux / macOS
pip install -r requirements.txt
```

主要依赖包：

```
Flask、Flask-Cors、Flask-Login              # Web 后端
PyMySQL、SQLAlchemy                          # MySQL 访问
Scrapy、fake-useragent、scrapy-user-agents   # 爬虫
pandas、matplotlib、numpy                    # 数据处理与绘图
snownlp、jieba、wordcloud                    # 情感分析与词云
openai、requests、emoji、python-dotenv、chardet   # DeepSeek 调用与工具库
```

前端依赖（位于 `fortend/weibo-dashboard/`，目录名保留原拼写）：

```bash
cd fortend/weibo-dashboard
npm install
```

## 快速开始

### 1. 初始化数据库

`sql` 文件为建表脚本（无扩展名）。在 MySQL 客户端中执行：

```sql
CREATE DATABASE IF NOT EXISTS weibo_data DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE weibo_data;
SOURCE /本项目路径/sql;
```

> 代码默认连接本机 MySQL：`root / 123456 / weibo_data`，不同请同步修改 `app.py` 中的 `pymysql.connect(...)` 配置。

### 2. 配置微博 Cookie

复制示例文件并填入浏览器中获取的 Cookie：

```bash
cp utils/cookie_config.example.json utils/cookie_config.json
```

```json
{ "SUB": "你的SUB", "SUBP": "你的SUBP" }
```

### 3. 创建管理员账号（初始密码）

```bash
python insertadmin.py
```

> ⚠️ **初始账号密码**
>
> - 用户名：`admin`
> - 密码：`admin123`
>
> 公开部署或多人使用前，请务必登录后台修改默认密码。

### 4. 启动后端

```bash
python app.py          # 默认监听 http://127.0.0.1:5000
```

### 5. 启动前端

```bash
cd fortend/weibo-dashboard
npm run serve          # 默认监听 http://localhost:8080
```

浏览器打开 `http://localhost:8080`，使用管理员账号登录后，在「爬虫控制」页配置关键词并启动爬虫，在「数据库管理」「词云分析」「主页」查看结果。

## 界面截图

| 数据库管理（真实采集数据） | 情感分布 | 词云 |
| --- | --- | --- |
| ![数据库管理](screenshots/database.png) | ![情感分布](screenshots/sentiment_pie.png) | ![词云](screenshots/wordcloud.png) |

![热度分析](screenshots/hotness.png)

## 目录结构

```text
.
├── app.py                         # Flask 后端入口
├── insertadmin.py                 # 管理员初始化脚本（admin / admin123）
├── requirements.txt               # Python 依赖
├── sql                            # MySQL 建表脚本（无扩展名）
├── utils/                         # Cookie、情感分析、词云、运行时配置
├── weibo/                         # 微博 Scrapy 项目
├── hot_events/                    # 热门事件 Scrapy 项目
├── fortend/weibo-dashboard/       # Vue3 前端
└── screenshots/                   # 运行截图
```

## 敏感信息说明

以下本地文件已被 `.gitignore` 忽略，不会进入仓库：

- `.env`：DeepSeek API Key、代理账号
- `utils/cookie_config.json`：微博 Cookie
- `utils/spider_config.json`、`utils/progress.json`：爬虫配置与断点进度
- `*.log`、`spider_status.json` 等运行时文件

## 常见问题

- **Cookie 失效**：重新登录微博，在开发者工具中复制新的 `SUB` / `SUBP` 更新
- **DeepSeek 分析失败**：检查 `.env` 中的 `DEEPSEEK_API_KEY`；基础 SnowNLP 情感分析不依赖它
- **前端请求失败**：确认后端运行在 `http://localhost:5000`（见 `src/main.js` 中 `axios.defaults.baseURL`）
