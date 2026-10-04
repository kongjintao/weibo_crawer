import scrapy
import hashlib
from twisted.internet.error import TimeoutError, TCPTimedOutError
import json
import pymysql
import os
from urllib.parse import quote
from weibo.items import WeiboItem, CommentItem
from datetime import datetime, timedelta
import sys
# 添加根目录到Python路径
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# 导入根目录下的cookie_tool
from utils.cookie_tool import input_cookies
import re
import emoji
import os
import logging
# 直接使用Scrapy的日志系统
logger = logging.getLogger(__name__)

class WeiboSpider(scrapy.Spider):
    name = "weibo"

    custom_settings = {
        'COOKIES_ENABLED': True,
        'DEFAULT_REQUEST_HEADERS': {
            'Referer': 'https://weibo.com/',
            'X-Requested-With': 'XMLHttpRequest'
        },
        'RETRY_TIMES': 3,
        'RETRY_HTTP_CODES': [403, 500, 502, 503, 504]
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.logger.info("开始初始化微博爬虫")

        # 读取 spider_config.json
        config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))), "utils", "spider_config.json")

        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                self.spider_config = json.load(f)
                self.logger.info(f"成功加载爬虫配置: {self.spider_config}")
        except Exception as e:
            self.logger.error(f"加载爬虫配置失败: {e}")
            self.spider_config = {
                "keywords": ["2025考研"],
                "article_priority": 0,
                "comment_priority": 10,
                "subcomment_priority": 15
            }
        try:
            self.weibo_cookies = input_cookies()
        except Exception as e:
            print("Cookie输入失败")
            # 添加数据库连接用于去重
            # 正确位置：无论 Cookie 成功与否都要连接数据库
        self.db = pymysql.connect(
            host='localhost',
            port=3306,
            user='root',
            password='123456',
            database='weibo_data',
            charset='utf8mb4'
         )
        self.cursor = self.db.cursor()
        print("数据库正确连接")

    def start_requests(self):
        # 每次 start_requests 动态读取最新配置
        config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))), "utils", "spider_config.json")

        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                self.spider_config = json.load(f)
                self.logger.info(f"动态重新加载爬虫配置: {self.spider_config}")
        except Exception as e:
            self.logger.error(f"动态加载爬虫配置失败: {e}")
            self.spider_config = {
                "keywords": ["2025考研"],
                "article_priority": 0,
                "comment_priority": 10,
                "subcomment_priority": 15
            }

        keywords = self.spider_config.get('keywords', ["2025考研"])
        if not keywords:
            self.logger.error("没有关键词可爬取！请检查配置文件")
            return
            
        base_url = "https://s.weibo.com/weibo?q={}&page={}"
        # 加载进度
        progress = self.load_progress()
        self.logger.info(f"已加载进度信息: {progress}")

        for keyword in keywords:
            start_page = progress.get(keyword, {}).get('current_page', 0) + 1
            url = base_url.format(quote(keyword), start_page)
            self.logger.info(f"准备爬取关键词: {keyword}，从第 {start_page} 页开始")
            self.logger.info(f"发送请求到: {url}")
            
            # 检查cookie是否有效
            if not self.weibo_cookies or not any(key in self.weibo_cookies for key in ['SUB', 'SUBP']):
                self.logger.error(f"Cookie无效！请检查Cookie配置。当前Cookie: {self.weibo_cookies}")
            
            yield scrapy.Request(
                url=url,
                cookies=self.weibo_cookies,
                meta={'keyword': keyword, 'page': start_page, 'cookiejar': 'weibo_cookie'},
                callback=self.parse,
                errback=self.handle_error,
                dont_filter=True,
                priority=self.spider_config.get('article_priority', 0)
            )

    def parse(self, response):
        page_count_text = response.xpath('//ul[@class="s-scroll"]/li[last()]/a/text()').get()
        if page_count_text and page_count_text.isdigit():
            total_pages = int(page_count_text)
        else:
            total_pages = 50  # 给个合理默认值，比如 50
        if self._check_login_failed(response):
            self.logger.error("登录状态失效，请更新Cookie")
            self.crawler.stats.inc_value('retry/cookie_expired')
            return

        keyword = response.meta.get('keyword', 'default_keyword')
        page = response.meta.get('page', 1)

        # 处理所有卡片
        for card in response.css('div.card-wrap'):
            try:
                item = WeiboItem()
                item['keyword'] = keyword

                post_id = self._extract_post_id(card)
                if post_id == 'unknown':
                    self.logger.warning("未提取到微博 post_id，跳过")
                    continue

                # 跳过已存在的post_id
                self.cursor.execute("SELECT COUNT(*) FROM posts WHERE post_id = %s", (post_id,))
                if self.cursor.fetchone()[0] > 0:
                    self.logger.info(f"已存在微博 {post_id}，跳过")
                    continue

                user = card.xpath('.//a[@class="name"]/text()').get(default='未知')
                item['user'] = user

                raw_content = self.get_full_content(card)
                item['content'] = self.clean_content(raw_content)
                created_time_raw = card.xpath('.//div[contains(@class, "from")]/a/text()').get()
                item['created_at'] = self.parse_time(created_time_raw) if created_time_raw else datetime.now()

                item['post_id'] = post_id
                item['reposts'] = self._safe_extract_count(card, '转发')
                item['comments'] = self._safe_extract_count(card, '评论')
                item['likes'] = self._safe_extract_count(card, '赞')

                yield item

                # 获取评论
                comment_url = f"https://weibo.com/ajax/statuses/buildComments?is_reload=1&id={post_id}&is_show_bulletin=3&fetch_level=0"
                yield scrapy.Request(
                    url=comment_url,
                    cookies=self.weibo_cookies,
                    meta={'post_id': post_id},
                    callback=self.parse_comments,
                    errback=self.handle_error,
                    dont_filter=True,
                    priority=self.spider_config.get('comment_priority', 10)  # 评论请求优先级
                )

            except Exception as e:
                self.logger.error(f"解析异常: {str(e)}")
        # 保存爬取进度
        self.save_progress(keyword, page, total_pages)
        # 翻页逻辑
        next_page_flag = response.xpath('//a[contains(text(), "下一页")]')
        if next_page_flag:
            next_page_num = page + 1
            keyword_encoded = quote(keyword)
            next_url = f"https://s.weibo.com/weibo?q={keyword_encoded}&page={next_page_num}"
            self.logger.info(f"翻页到: {next_url}")
            yield scrapy.Request(
                url=next_url,
                cookies=self.weibo_cookies,
                meta={'keyword': keyword, 'page': next_page_num, 'cookiejar': 'weibo_cookie'},
                callback=self.parse,
                errback=self.handle_error,
                priority=self.spider_config.get('article_priority', 0)
            )
        else:
            self.logger.info(f"关键词 [{keyword}] 已抓取完所有页面")

    def get_full_content(self, selector):
        """优化内容提取逻辑"""
        # 优先获取展开后的完整内容
        full_text = selector.css('.weibo-text::text').getall()
        if not full_text:
            # 回退获取截断内容
            full_text = selector.css('p.txt::text').getall()
        return ''.join(full_text).replace('O网页链接', '').strip()

    def _check_login_failed(self, response):
        """检测登录状态是否失效"""
        login_check_points = [
            'security_check' in response.url,  # 验证码页面
            'passport.weibo.com' in response.url,  # 登录跳转
            '您还没有登录' in response.text  # 页面提示
        ]
        return any(login_check_points)
    def _clean_text(self, text):
        return text.replace('O网页链接', '').replace('\u200b', '').strip()

    def _safe_extract_count(self, selector, label):
        try:
            if label == "转发":
                icon = selector.xpath('.//i[contains(@class, "woo-font--retweet")]')
                if icon:
                    a_tag = icon.xpath('ancestor::a[1]')
                    text = a_tag.xpath('.//text()').getall()
                    raw_text = ''.join(text).strip()
                    self.logger.debug(f"原始转发文本: {raw_text}")
                    return self._parse_count(text)

            elif label == "评论":
                icon = selector.xpath('.//i[contains(@class, "woo-font--comment")]')
                if icon:
                    a_tag = icon.xpath('ancestor::a[1]')
                    text = a_tag.xpath('.//text()').getall()
                    raw_text = ''.join(text).strip()
                    self.logger.debug(f"原始评论文本: {raw_text}")
                    return self._parse_count(text)

            elif label == "赞":
                like_text = selector.xpath('.//span[contains(@class, "woo-like-count")]/text()').get()
                raw_text = like_text.strip() if like_text else ''
                self.logger.debug(f"原始点赞文本: {raw_text}")
                if raw_text.isdigit():
                    return int(raw_text)

            return 0
        except Exception as e:
            self.logger.warning(f"提取 {label} 数量失败: {e}")
            return 0

    def _parse_count(self, text_list):
        """辅助方法：从字符串列表中提取整数"""
        try:
            for t in text_list:
                count = re.search(r'\d+', t)
                if count:
                    return int(count.group())
        except:
            return 0
        return 0

    def _extract_time(self, selector):
        return selector.css('p.from a::text').re_first(r'(\d{2}月\d{2}日)') or '未知时间'

    def handle_error(self, failure):
        self.logger.error(f"请求失败: {failure.request.url}")
        self.logger.error(f"失败原因: {repr(failure.value)}")
        if failure.check(scrapy.exceptions.IgnoreRequest):
            self.logger.warning("被忽略的请求")
        elif failure.check(TimeoutError, TCPTimedOutError):
            self.logger.warning("请求超时")
        else:
            self.logger.error(f"其他错误: {failure.getErrorMessage()}")

    def clean_content(self, text):
        """深度清洗微博文本（修正参数问题）"""
        if not text:
            return ''

        # 移除emoji表情符号
        text = emoji.replace_emoji(text, replace='')

        # 修正正则表达式模式
        cleaned = re.sub(
            r'[\u200b-\u200d\uFEFF\u202a-\u202e]|'  # 零宽字符
            r'[▲▼◆◇★☆☀⚡♨ⓍⓏ]|'                    # 微博装饰符号
            r'&nbsp;|'                              # HTML空格
            r'(【.*?】|$$.*?$$|#.*?#)',             # 修正话题标记正则
            '',
            text
        )

        # 处理转义Unicode表情
        cleaned = re.sub(r'\\U000[0-9a-fA-F]{4,5}', '', cleaned)

        # 标准化空白字符
        cleaned = re.sub(r'\s+', ' ', cleaned).strip()

        return cleaned

    def _extract_post_id(self, selector):
        mid = selector.xpath('.//@mid').get()
        return mid or 'unknown'

    def parse_time(self, time_str):
        now = datetime.now()
        try:
            if not time_str:
                return now

            time_str = time_str.strip()
            # 处理 "刚刚"
            if "刚刚" in time_str:
                return now
            # 处理分钟
            elif "分钟" in time_str:
                minutes = int(re.search(r"(\d+)", time_str).group(1))
                return now - timedelta(minutes=minutes)
            # 处理小时
            elif "小时" in time_str:
                hours = int(re.search(r"(\d+)", time_str).group(1))
                return now - timedelta(hours=hours)
            # 处理 "今天" 格式
            elif "今天" in time_str:
                match = re.search(r"今天\s*(\d{1,2}):(\d{2})", time_str)

                if match:
                    hour, minute = match.groups()
                    return datetime(now.year, now.month, now.day, int(hour), int(minute))
            elif "昨天" in time_str:
                match = re.search(r"昨天\s*(\d{1,2}):(\d{2})", time_str)
                if match:
                    hour, minute = match.groups()
                    return (now - timedelta(days=1)).replace(hour=int(hour), minute=int(minute), second=0,
                                                             microsecond=0)
            # 处理 "04月24日 22:17" 格式
            elif "月" in time_str and "日" in time_str:
                match = re.match(r"(\d{2})月(\d{2})日 (\d{2}):(\d{2})", time_str)
                if match:
                    month, day, hour, minute = match.groups()
                    return datetime(now.year, int(month), int(day), int(hour), int(minute))
            # 处理标准的日期格式，如 "2025-04-25 13:06"
            elif re.match(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}", time_str):
                return datetime.strptime(time_str, "%Y-%m-%d %H:%M")
            # 处理 "Tue Apr 22 18:27:06 +0800 2025" 格式
            elif re.match(r"[A-Za-z]{3} \w{3} \d{2} \d{2}:\d{2}:\d{2} \+\d{4} \d{4}", time_str):
                return datetime.strptime(time_str, "%a %b %d %H:%M:%S +0800 %Y")
        except Exception as e:
            self.logger.warning(f"时间解析失败: {time_str}, 错误: {e}")
        return now

    def parse_comments(self, response):
        try:
            post_id = response.meta['post_id']
            self.logger.info(f"进入 parse_comments 方法，正在处理 post_id: {post_id}")

            data = json.loads(response.text)
            if isinstance(data, list):
                comments_data = data
                max_id = None
            elif isinstance(data, dict):
                raw_data = data.get("data", None)
                if isinstance(raw_data, list):
                    comments_data = raw_data
                    max_id = data.get("max_id")
                elif isinstance(raw_data, dict):
                    comments_data = raw_data.get("data", [])
                    max_id = raw_data.get("max_id") or data.get("max_id")
                else:
                    self.logger.warning(f"无法识别评论数据结构: {type(raw_data)}")
                    return

            if not comments_data:
                self.logger.warning(f"评论为空: post_id={post_id}")
                return

            # 提取评论
            for comment in comments_data:
                comment_id = str(comment.get('id'))
                self.logger.debug(f"评论 ID: {comment_id}")

                # 检查数据库中是否已经存在该评论，避免存储重复数据
                self.cursor.execute("SELECT COUNT(*) FROM comments WHERE comment_id = %s", (comment_id,))
                if self.cursor.fetchone()[0] > 0:
                    self.logger.info(f"已存在评论 {comment_id}，跳过")
                    continue

                item = CommentItem()
                item['post_id'] = post_id
                item['comment_id'] = comment_id
                item['parent_comment_id'] = None
                item['user'] = comment.get('user', {}).get('screen_name', '未知')
                item['content'] = comment.get('text', '无内容')
                item['created_at'] = self.parse_time(comment.get('created_at'))
                item['level'] = 1  # 主评论
                yield item

                # 二级评论抓取
                if comment.get('total_number', 0) > 0:
                    yield from self.fetch_sub_comments(post_id, item['comment_id'])

            # 处理翻页
            if max_id:
                next_url = (
                    f"https://weibo.com/ajax/statuses/buildComments"
                    f"?is_reload=1&id={post_id}&is_show_bulletin=3"
                    f"&fetch_level=0&fetch_total_count=1&filter=all&max_id={max_id}"
                )
                yield scrapy.Request(
                    url=next_url,
                    cookies=self.weibo_cookies,
                    meta={'post_id': post_id},
                    callback=self.parse_comments,
                    errback=self.handle_error,
                    dont_filter=True,
                    priority=self.spider_config.get('comment_priority', 10)  # 评论请求优先级
                )

        except Exception as e:
            self.logger.error(f"评论解析失败: {e}")

    def fetch_sub_comments(self, post_id, parent_comment_id):
        next_url = (
            f"https://weibo.com/ajax/statuses/buildComments"
            f"?is_reload=1&id={post_id}&is_show_bulletin=3"
            f"&fetch_level=1&parent_comment_id={parent_comment_id}&fetch_total_count=1"
        )
        yield scrapy.Request(
            url=next_url,
            cookies=self.weibo_cookies,
            meta={'post_id': post_id, 'parent_comment_id': parent_comment_id},
            callback=self.parse_sub_comments,
            errback=self.handle_error,
            dont_filter=True,
            priority=self.spider_config.get('subcomment_priority', 15)  # 二级评论请求优先级
        )

    def parse_sub_comments(self, response):
        try:
            post_id = response.meta.get('post_id')
            parent_comment_id = response.meta.get('parent_comment_id')
            data = json.loads(response.text)

            if isinstance(data, list):
                comments_data = data
                max_id = None
            elif isinstance(data, dict):
                raw_data = data.get("data", None)
                if isinstance(raw_data, list):
                    comments_data = raw_data
                    max_id = data.get("max_id")
                elif isinstance(raw_data, dict):
                    comments_data = raw_data.get("data", [])
                    max_id = raw_data.get("max_id") or data.get("max_id")
                else:
                    self.logger.warning(f"无法识别评论数据结构: {type(raw_data)}")
                    return

            # 提取二级评论
            for comment in comments_data:
                comment_id = str(comment.get('id'))
                self.logger.debug(f"二级评论 ID: {comment_id}")

                # 检查数据库中是否已经存在该评论，避免存储重复数据
                self.cursor.execute("SELECT COUNT(*) FROM comments WHERE comment_id = %s", (comment_id,))
                if self.cursor.fetchone()[0] > 0:
                    self.logger.info(f"已存在二级评论 {comment_id}，跳过")
                    continue

                item = CommentItem()
                item['post_id'] = post_id
                item['comment_id'] = comment_id
                item['parent_comment_id'] = parent_comment_id
                item['user'] = comment.get('user', {}).get('screen_name', '未知')
                item['content'] = comment.get('text', '无内容')
                created_time_raw = comment.get('created_at')
                item['created_at'] = self.parse_time(created_time_raw) if created_time_raw else datetime.now()
                item['level'] = 2  # 二级评论
                yield item

            max_id = data.get('max_id')
            if max_id:
                next_url = (
                    f"https://weibo.com/ajax/statuses/buildComments"
                    f"?is_reload=1&id={post_id}&is_show_bulletin=3"
                    f"&fetch_level=1&parent_comment_id={parent_comment_id}&max_id={max_id}"
                )
                yield scrapy.Request(
                    url=next_url,
                    cookies=self.weibo_cookies,
                    meta={'post_id': post_id, 'parent_comment_id': parent_comment_id},
                    callback=self.parse_sub_comments,
                    errback=self.handle_error,
                    dont_filter=True,
                    priority=self.spider_config.get('subcomment_priority', 15)  # 二级评论请求优先级
                )

        except Exception as e:
            self.logger.error(f"二级评论解析失败: {e}")

    def load_progress(self):
        """读取 progress.json，获取每个关键词的上次爬到哪一页"""
        config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))), 'utils', 'progress.json')
        if os.path.exists(config_path):
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                self.logger.warning(f"读取进度失败: {e}")
        return {}

    def save_progress(self, keyword, current_page, total_pages):
        """保存 progress.json，更新关键词的当前页码和总页数"""
        progress_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))), 'utils', 'progress.json')
        progress = self.load_progress()
        progress[keyword] = {
            "current_page": current_page,
            "total_pages": total_pages
        }
        try:
            with open(progress_path, 'w', encoding='utf-8') as f:
                json.dump(progress, f, ensure_ascii=False, indent=2)
        except Exception as e:
            self.logger.warning(f"写入进度失败: {e}")

    def closed(self, reason):
        if hasattr(self, 'db') and self.db:
            self.db.close()
            self.logger.info("数据库连接关闭")

        # 更新爬虫状态
        status_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))), 'spider_status.json')
        try:
            with open(status_path, 'w', encoding='utf-8') as f:
                json.dump({"status": "completed"}, f)
        except Exception as e:
            self.logger.error(f"更新状态失败：{e}")



