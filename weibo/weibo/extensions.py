from scrapy import signals

class CookieMonitor:
    def __init__(self, crawler):
        self.crawler = crawler
        crawler.signals.connect(self.spider_closed, signal=signals.spider_closed)

    @classmethod
    def from_crawler(cls, crawler):
        return cls(crawler)

    def spider_closed(self, spider):
        if spider.name == 'weibo' and spider.crawler.stats.get_value('retry/cookie_expired') > 3:
            print("\n⚠️ 建议更新Cookie：当前Cookie已失效超过3次")