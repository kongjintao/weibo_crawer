import os

try:
    from dotenv import load_dotenv

    load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), ".env"))
except ImportError:
    pass

# Scrapy 核心配置
BOT_NAME = 'weibo'
SPIDER_MODULES = ['weibo.spiders']
NEWSPIDER_MODULE = 'weibo.spiders'
USER_AGENT = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
ROBOTSTXT_OBEY = False
# 限制爬虫请求速率
DOWNLOAD_DELAY = 2
CONCURRENT_REQUESTS = 10  # 根据你的情况适当增加并发数
CONCURRENT_REQUESTS_PER_DOMAIN = 3  # 增加每个域名的并发数
RANDOMIZE_DOWNLOAD_DELAY = True
# 快代理配置从本地环境变量读取，真实账号不要提交到仓库
KDL_PROXY_SERVER = os.getenv("KDL_PROXY_SERVER", "")
KDL_USERNAME = os.getenv("KDL_USERNAME", "")
KDL_PASSWORD = os.getenv("KDL_PASSWORD", "")
PROXY_RETRY_LIMIT = int(os.getenv("PROXY_RETRY_LIMIT", "3"))

# 中间件配置
DOWNLOADER_MIDDLEWARES = {
    'weibo.middlewares.KdlProxyMiddleware': 543,  # 启用快代理中间件
    # 'scrapy.downloadermiddlewares.httpproxy.HttpProxyMiddleware': None,
    'scrapy.downloadermiddlewares.retry.RetryMiddleware': 550,  # 启用重试中间件
}

# 蜘蛛中间件配置
SPIDER_MIDDLEWARES = {
    'weibo.middlewares.CoreStatsFixMiddleware': 543,
}

# 请求设置
DOWNLOAD_DELAY = 3
DOWNLOAD_TIMEOUT = 120
RETRY_TIMES = 3
RETRY_HTTP_CODES = [403, 500, 502, 503, 504, 408, 429]  # 添加常见错误代码

# 调试配置
LOG_LEVEL = 'DEBUG'
LOG_ENCODING = 'utf-8'  # 强制使用UTF-8编码
LOG_FORMAT = '%(asctime)s [%(levelname)s] %(message)s'
LOG_DATEFORMAT = '%Y-%m-%d %H:%M:%S'

# 使用自定义日志路径
LOG_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'utils', 'spider.log')
# 确保包含LOG_FILE的目录存在
log_dir = os.path.dirname(LOG_FILE)
if not os.path.exists(log_dir):
    os.makedirs(log_dir)

PROXY_DEBUG = True
#启动数据库存储管道
ITEM_PIPELINES = {
    'weibo.pipelines.WeiboPipeline': 300,
}
CLOSESPIDER_TIMEOUT = 3600  # 爬虫时间设置为 300 秒（即 5 分钟）
DUPEFILTER_DEBUG = True
