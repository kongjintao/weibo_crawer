import scrapy
from itemloaders.processors import TakeFirst, MapCompose
from w3lib.html import remove_tags
import re

def clean_text(text):
    """统一文本清洗处理器"""
    # 去除零宽字符和额外的空格
    text = text.replace('\u200b', '').strip()
    # 可以进一步添加更多清洗规则
    text = re.sub(r'\s+', ' ', text)  # 合并多余的空白字符
    return text

class WeiboItem(scrapy.Item):
    keyword = scrapy.Field(output_processor=TakeFirst())
    content = scrapy.Field(input_processor=MapCompose(remove_tags, clean_text), output_processor=TakeFirst())
    user = scrapy.Field(input_processor=MapCompose(str.strip), output_processor=TakeFirst())
    reposts = scrapy.Field(input_processor=MapCompose(int), output_processor=TakeFirst())
    comments = scrapy.Field(input_processor=MapCompose(int), output_processor=TakeFirst())
    likes = scrapy.Field(input_processor=MapCompose(int), output_processor=TakeFirst())

    created_at = scrapy.Field()  # 微博创建时间
    crawl_time = scrapy.Field()  # 爬取时间
    post_id = scrapy.Field(output_processor=TakeFirst())  # 微博的 post_id，唯一标识符


class CommentItem(scrapy.Item):
    post_id = scrapy.Field()  # 所属微博的 post_id
    comment_id = scrapy.Field()  # 评论的 comment_id
    parent_comment_id = scrapy.Field()  # 父评论的 comment_id（如果是二级评论）
    user = scrapy.Field()  # 评论用户
    content = scrapy.Field()  # 评论内容
    created_at = scrapy.Field()  # 评论创建时间
    level = scrapy.Field()  # 评论级别：1 表示主评论，2 表示二级评论

