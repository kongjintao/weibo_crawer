import pymysql
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

class HotEventsPipeline:
    def __init__(self):
        self.conn = None
        self.cursor = None

    def open_spider(self, spider):
        try:
            self.conn = pymysql.connect(
                host='localhost',
                port=3306,
                user='root',
                password='123456',
                database='weibo_data',
                charset='utf8mb4'
            )
            self.cursor = self.conn.cursor()
            logger.info("数据库连接成功")
        except Exception as e:
            logger.error(f"数据库连接失败: {e}")

    def process_item(self, item, spider):
        try:
            # 检查是否已存在相同的事件（根据标题判断）
            self.cursor.execute(
                "SELECT COUNT(*) FROM hot_events WHERE title = %s",
                (item['title'],)
            )
            exists = self.cursor.fetchone()[0] > 0

            if exists:
                logger.info(f"事件已存在，更新: {item['title']}")
                # 更新现有记录
                sql = """
                UPDATE hot_events SET 
                event_id = %s, `rank` = %s, hot_value = %s, category = %s, 
                url = %s, content = %s, created_at = %s, crawl_time = %s
                WHERE title = %s
                """
                params = (
                    item['event_id'], item['rank'], item['hot_value'], item['category'],
                    item['url'], item['content'], item['created_at'], datetime.now(),
                    item['title']
                )
            else:
                logger.info(f"新增事件: {item['title']}")
                # 插入新记录
                sql = """
                INSERT INTO hot_events
                (event_id, title, `rank`, hot_value, category, url, content, created_at, crawl_time)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """
                params = (
                    item['event_id'], item['title'], item['rank'], item['hot_value'],
                    item['category'], item['url'], item['content'], item['created_at'],
                    datetime.now()
                )

            self.cursor.execute(sql, params)
            self.conn.commit()
            
        except Exception as e:
            self.conn.rollback()
            logger.error(f"处理事件数据失败: {e}")
        
        return item

    def close_spider(self, spider):
        if self.conn:
            self.conn.close()
            logger.info("数据库连接关闭") 