import scrapy
import json
import hashlib
import logging
import os
import re
import sys
from datetime import datetime
from hot_events.items import HotEventItem
from urllib.parse import urljoin
import pymysql

# 添加根目录到Python路径
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# 导入根目录下的cookie_tool
from utils.cookie_tool import input_cookies

# 配置日志
log_formatter = logging.Formatter('%(asctime)s [%(levelname)s] %(message)s')
log_file = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))), 'utils', 'hot_events.log')
file_handler = logging.FileHandler(log_file, mode='a', encoding='utf-8')
file_handler.setFormatter(log_formatter)

# 设置日志级别
logger = logging.getLogger()
logger.setLevel(logging.DEBUG)
logger.addHandler(file_handler)

class HotEventsSpider(scrapy.Spider):
    name = "hot_events_spider"
    custom_settings = {
        'COOKIES_ENABLED': True,
        'DEFAULT_REQUEST_HEADERS': {
            'Referer': 'https://weibo.com/',
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'X-Requested-With': 'XMLHttpRequest'
        },
        'RETRY_TIMES': 3,
        'RETRY_HTTP_CODES': [403, 500, 502, 503, 504]
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.logger.info("开始初始化热门事件爬虫")
        
        # 获取微博Cookie
        try:
            self.weibo_cookies = input_cookies()
            self.logger.info("成功加载微博Cookie")
        except Exception as e:
            self.logger.error(f"Cookie加载失败: {e}")
            self.weibo_cookies = {}
        
        # 初始化数据库连接
        try:
            self.db = pymysql.connect(
                host='localhost',
                port=3306,
                user='root',
                password='123456',
                database='weibo_data',
                charset='utf8mb4'
            )
            self.cursor = self.db.cursor()
            self.logger.info("数据库连接成功")
        except Exception as e:
            self.logger.error(f"数据库连接失败: {e}")

    def start_requests(self):
        # 微博热搜榜URL
        urls = [
            "https://weibo.com/ajax/side/hotSearch",  # 综合热搜
            "https://weibo.com/ajax/statuses/hot_band" # 实时热点
        ]
        
        for url in urls:
            self.logger.info(f"开始爬取URL: {url}")
            yield scrapy.Request(
                url=url,
                cookies=self.weibo_cookies,
                callback=self.parse,
                errback=self.handle_error,
                meta={'url_type': 'hot_search' if 'hotSearch' in url else 'hot_band'}
            )

    def parse(self, response):
        url_type = response.meta.get('url_type')
        self.logger.info(f"开始解析 {url_type} 返回数据")
        
        try:
            data = json.loads(response.text)
            
            if url_type == 'hot_search':
                items = data.get('data', {}).get('realtime', [])
                category = "热搜榜"
            else:  # hot_band
                items = data.get('data', {}).get('band_list', [])
                category = "热点榜"
            
            for idx, event in enumerate(items):
                try:
                    if not event:
                        continue
                    
                    # 提取事件信息
                    title = event.get('note', '') or event.get('word', '')
                    if not title:
                        continue
                    
                    # 创建独特的事件ID
                    event_id = hashlib.md5(f"{title}_{category}".encode()).hexdigest()
                    
                    item = HotEventItem()
                    item['event_id'] = event_id
                    item['title'] = title
                    item['rank'] = idx + 1
                    
                    # 热度值
                    raw_hot = event.get('raw_hot', 0) or event.get('num', 0)
                    try:
                        hot_value = int(raw_hot)
                    except:
                        hot_value = 0
                    item['hot_value'] = hot_value
                    
                    item['category'] = category
                    
                    # 链接
                    url = event.get('url', '')
                    if url:
                        if not url.startswith('http'):
                            url = urljoin('https://s.weibo.com', url)
                    item['url'] = url
                    
                    # 内容描述
                    item['content'] = event.get('desc', '') or event.get('word_scheme', '')
                    item['created_at'] = datetime.now()
                    item['crawl_time'] = datetime.now()
                    
                    # 获取详细内容
                    if url:
                        yield scrapy.Request(
                            url=url,
                            cookies=self.weibo_cookies,
                            callback=self.parse_detail,
                            errback=self.handle_error,
                            meta={'item': item}
                        )
                    else:
                        yield item
                        
                except Exception as e:
                    self.logger.error(f"解析事件失败: {e}")
                    
        except Exception as e:
            self.logger.error(f"解析响应失败: {e}")

    def parse_detail(self, response):
        item = response.meta.get('item')
        
        try:
            # 提取页面中的事件详情
            # 微博事件页面结构复杂，使用选择器尝试提取更多内容
            detail = response.css('.card-wrap .card-topic-content::text').get()
            if detail:
                item['content'] = detail.strip()
            
            # 如果没有详情，尝试从meta标签中提取
            if not item['content']:
                meta_desc = response.css('meta[name="description"]::attr(content)').get()
                if meta_desc:
                    item['content'] = meta_desc.strip()
            
            # 进一步清洗内容
            if item['content']:
                item['content'] = re.sub(r'\s+', ' ', item['content']).strip()
            
            self.logger.info(f"获取事件详情成功: {item['title']}")
            yield item
            
        except Exception as e:
            self.logger.error(f"解析事件详情失败: {e}")
            yield item  # 即使失败也返回原始项目

    def handle_error(self, failure):
        self.logger.error(f"请求失败: {failure.request.url}")
        if failure.check(scrapy.exceptions.IgnoreRequest):
            self.logger.warning("被忽略的请求")
        elif failure.check(TimeoutError, TCPTimedOutError):
            self.logger.warning("请求超时")

    def closed(self, reason):
        self.logger.info(f"爬虫结束，原因：{reason}")
            
        if hasattr(self, 'db') and self.db:
            self.db.close()
            self.logger.info("数据库连接关闭") 