import scrapy

class HotEventItem(scrapy.Item):
    event_id = scrapy.Field()  # 事件ID（用于去重）
    title = scrapy.Field()     # 事件标题
    rank = scrapy.Field()      # 事件排名
    hot_value = scrapy.Field() # 热度值
    category = scrapy.Field()  # 事件分类
    url = scrapy.Field()       # 事件链接
    content = scrapy.Field()   # 事件内容描述
    created_at = scrapy.Field() # 爬取时间
    crawl_time = scrapy.Field() # 爬取时间 