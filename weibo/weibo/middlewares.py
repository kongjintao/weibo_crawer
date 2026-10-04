# middlewares.py
import base64
import logging
from scrapy.exceptions import NotConfigured
from scrapy.signals import spider_opened

logger = logging.getLogger(__name__)

class KdlProxyMiddleware(object):
    """
    快代理账号密码版中间件
    """
    def __init__(self, proxy_server, username, password, retry_limit=3):
        self.proxy_server = proxy_server
        self.username = username
        self.password = password
        self.retry_limit = retry_limit  # 添加 retry_limit

    @classmethod
    def from_crawler(cls, crawler):
        proxy_server = crawler.settings.get('KDL_PROXY_SERVER')
        username = crawler.settings.get('KDL_USERNAME')
        password = crawler.settings.get('KDL_PASSWORD')
        if not all([proxy_server, username, password]):
            raise NotConfigured("Kuaidaili proxy credentials are not configured")

        return cls(
            proxy_server=proxy_server,
            username=username,
            password=password,
            retry_limit=crawler.settings.getint('PROXY_RETRY_LIMIT', 3)
        )

    def process_request(self, request, spider):
        request.meta['proxy'] = self.proxy_server
        encoded_user_pass = base64.b64encode(f"{self.username}:{self.password}".encode()).decode()
        request.headers['Proxy-Authorization'] = f'Basic {encoded_user_pass}'

    def process_exception(self, request, exception, spider):
        retry_count = request.meta.get('proxy_retry_count', 0) + 1

        if retry_count <= self.retry_limit:
            logger.warning(f"代理请求异常，正在重试第 {retry_count} 次: {exception}")
            new_request = request.copy()
            new_request.dont_filter = True
            new_request.meta['proxy_retry_count'] = retry_count
            return new_request
        else:
            logger.error(f"代理重试超出上限({self.retry_limit})，放弃请求: {request.url}")
            return None

class CoreStatsFixMiddleware:
    """修复CoreStats计算时间错误的中间件"""
    
    @classmethod
    def from_crawler(cls, crawler):
        middleware = cls()
        crawler.signals.connect(middleware.spider_opened, signal=spider_opened)
        return middleware

    def spider_opened(self, spider):
        # 确保CoreStats组件的start_time被正确初始化
        from datetime import datetime
        for extension in spider.crawler.extensions.middlewares:
            if hasattr(extension, '__class__') and extension.__class__.__name__ == 'CoreStats':
                if not hasattr(extension, 'start_time') or extension.start_time is None:
                    extension.start_time = datetime.now()
                break
