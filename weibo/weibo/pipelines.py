import pymysql
from itemadapter import ItemAdapter
import re
from weibo.items import WeiboItem, CommentItem
from datetime import datetime
from w3lib.html import remove_tags

class WeiboPipeline:
    def open_spider(self, spider):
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
            self.count = 0  # 记录处理的条数，用于批量提交
            print("✅ 数据库正确连接")  # ✅ 添加：数据库连接确认
        except pymysql.MySQLError as e:
            spider.logger.error(f"数据库连接失败: {e}")
            raise

    def process_item(self, item, spider):
        try:
            # 处理 WeiboItem
            if isinstance(item, WeiboItem):
                adapter = ItemAdapter(item)
                item['crawl_time'] = datetime.now()
                try:
                    # 插入 WeiboItem 数据
                    self.cursor.execute('''
                        INSERT INTO posts (
                            post_id, keyword, content, user, reposts, comments, likes, 
                            created_at, crawl_time
                        ) 
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ''', (
                        adapter['post_id'],  # Weibo post ID
                        adapter['keyword'],  # 关键词
                        adapter['content'],  # 清洗后的微博内容
                        adapter['user'],  # 用户名
                        adapter['reposts'],  # 转发数
                        adapter['comments'],  # 评论数
                        adapter['likes'],  # 点赞数
                        adapter['created_at'],  # 创建时间
                        adapter['crawl_time'],  # 爬取时间
                    ))

                    self.count += 1
                    if self.count % 100 == 0:  # 每处理 100 条数据提交一次
                        self.db.commit()
                        spider.logger.info(f"提交 {self.count} 条微博到数据库")
                        self.count = 0  # 重置计数

                except pymysql.MySQLError as e:
                    spider.logger.error(f"微博数据存储失败: {e}")
                    self.db.rollback()  # 出错时回滚

            # 处理 CommentItem
            elif isinstance(item, CommentItem):
                adapter = ItemAdapter(item)
                try:
                    # 存储评论数据
                    self.cursor.execute('''
                        INSERT INTO comments (post_id, comment_id, parent_comment_id, user, content, created_at, level)
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ''', (
                        adapter['post_id'],  # 微博的 post_id
                        adapter['comment_id'],  # 评论的 comment_id
                        adapter.get('parent_comment_id', None),  # 父评论 ID（如果是二级评论）
                        adapter['user'],  # 评论用户
                        adapter['content'],  # 评论内容
                        adapter['created_at'],  # 评论时间
                        adapter['level']  # 评论级别（1为主评论，2为二级评论）
                    ))

                    self.count += 1
                    if self.count % 100 == 0:  # 每处理 100 条评论提交一次
                        self.db.commit()
                        spider.logger.info(f"提交 {self.count} 条评论到数据库")
                        self.count = 0  # 重置计数

                except pymysql.MySQLError as e:
                    spider.logger.error(f"评论数据存储失败: {e}")
                    self.db.rollback()  # 出错时回滚

        except Exception as e:
            spider.logger.error(f"处理数据时发生错误: {e}")

    def close_spider(self, spider):
        try:
            # 如果在处理过程中有数据，还没有提交，则提交
            if self.count > 0:
                self.db.commit()
                spider.logger.info(f"提交 {self.count} 条数据到数据库")
            self.db.close()
            spider.logger.info("🔚 数据库连接关闭")
        except pymysql.MySQLError as e:
            spider.logger.error(f"关闭数据库时发生错误: {e}")
            self.db.rollback()

