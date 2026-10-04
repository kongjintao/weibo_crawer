import pymysql
import jieba
import numpy as np
from wordcloud import WordCloud
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
from datetime import datetime, timedelta
import os
import re
import pandas as pd
from collections import Counter
import logging
import json

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 配置中文字体
try:
    font_path = 'C:/Windows/Fonts/simhei.ttf'  # Windows 默认黑体
    font = FontProperties(fname=font_path)
except:
    logger.warning("无法加载指定字体，将使用系统默认字体")
    font = None

# 停用词列表
STOPWORDS = set([
    '的', '了', '在', '是', '我', '有', '和', '就', '不', '人', '都', 
    '一', '一个', '上', '也', '很', '到', '说', '要', '去', '你', '会', 
    '着', '没有', '看', '好', '自己', '这', '太', '那', '啊', '吧', '吗',
    '讲真', '热搜', '微博', '网友', '来源', '转发', '#', '【', '】', '！',
    '？', '：', '；', '，', '。', '、'
])

def get_db_connection():
    """创建数据库连接"""
    try:
        conn = pymysql.connect(
            host='localhost',
            port=3306,
            user='root',
            password='123456',
            database='weibo_data',
            charset='utf8mb4'
        )
        return conn
    except Exception as e:
        logger.error(f"数据库连接失败: {e}")
        return None

def get_events_by_date(start_date, end_date=None):
    """根据日期区间获取热门事件数据"""
    conn = get_db_connection()
    if not conn:
        return []
    
    try:
        if not end_date:
            end_date = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        cursor = conn.cursor()
        sql = """
        SELECT title, content 
        FROM hot_events 
        WHERE created_at BETWEEN %s AND %s 
        ORDER BY hot_value DESC
        """
        cursor.execute(sql, (start_date, end_date))
        results = cursor.fetchall()
        
        events = []
        for row in results:
            title, content = row
            combined_text = f"{title} {content}" if content else title
            events.append(combined_text)
        
        logger.info(f"获取到 {len(events)} 条事件数据")
        return events
    
    except Exception as e:
        logger.error(f"查询事件数据失败: {e}")
        return []
    
    finally:
        conn.close()

def generate_wordcloud(texts, filter_date, save_path=None):
    """生成词云图像"""
    if not texts:
        logger.warning("没有文本数据，无法生成词云")
        return None
    
    # 合并所有文本
    combined_text = ' '.join(texts)
    
    # 中文分词
    words = jieba.cut(combined_text)
    
    # 过滤停用词
    filtered_words = ' '.join([word for word in words if len(word) > 1 and word not in STOPWORDS])
    
    # 创建词云
    wc = WordCloud(
        font_path=font_path if os.path.exists(font_path) else None,
        width=800, 
        height=400,
        background_color='white',
        max_words=100,
        contour_width=1,
        contour_color='steelblue'
    )
    
    # 生成词云
    if not filtered_words:
        logger.warning("过滤后没有足够的词语，无法生成词云")
        return None
    
    try:
        wc.generate(filtered_words)
        
        # 配置图像尺寸
        plt.figure(figsize=(10, 5))
        plt.imshow(wc, interpolation='bilinear')
        plt.axis('off')
        
        # 保存文件
        current_time = datetime.now().strftime('%Y%m%d_%H%M%S')
        filter_date_str = filter_date.strftime('%Y%m%d')
        if not save_path:
            # 获取项目根目录
            project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            assets_dir = os.path.join(project_root, 'fortend', 'weibo-dashboard', 'src', 'assets')
            
            # 确保目录存在
            if not os.path.exists(assets_dir):
                os.makedirs(assets_dir)
            
            save_path = os.path.join(assets_dir, f'wordcloud_{filter_date_str}_{current_time}.png')
        
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        plt.close()
        
        logger.info(f"词云图已保存至: {save_path}")
        
        # 记录到数据库
        save_wordcloud_record(filter_date, save_path, len(texts))
        
        return save_path
    
    except Exception as e:
        logger.error(f"生成词云失败: {e}")
        return None

def save_wordcloud_record(filter_date, image_path, event_count):
    """保存词云生成记录到数据库"""
    conn = get_db_connection()
    if not conn:
        return
    
    try:
        cursor = conn.cursor()
        # 获取相对路径(仅保存文件名)
        image_filename = os.path.basename(image_path)
        
        sql = """
        INSERT INTO wordcloud_records 
        (filter_date, created_at, image_path, event_count) 
        VALUES (%s, %s, %s, %s)
        """
        cursor.execute(sql, (
            filter_date.strftime('%Y-%m-%d'),
            datetime.now(),
            image_filename,
            event_count
        ))
        conn.commit()
        logger.info("词云记录已保存到数据库")
    
    except Exception as e:
        conn.rollback()
        logger.error(f"保存词云记录失败: {e}")
    
    finally:
        conn.close()

def get_wordcloud_records():
    """获取所有词云记录"""
    conn = get_db_connection()
    if not conn:
        return []
    
    try:
        cursor = conn.cursor()
        sql = """
        SELECT id, filter_date, created_at, image_path, event_count 
        FROM wordcloud_records 
        ORDER BY created_at DESC
        """
        cursor.execute(sql)
        results = cursor.fetchall()
        
        records = []
        for row in results:
            id, filter_date, created_at, image_path, event_count = row
            records.append({
                'id': id,
                'filter_date': filter_date,
                'created_at': created_at.strftime('%Y-%m-%d %H:%M:%S'),
                'image_path': image_path,
                'event_count': event_count
            })
        
        return records
    
    except Exception as e:
        logger.error(f"获取词云记录失败: {e}")
        return []
    
    finally:
        conn.close()

def delete_wordcloud_record(record_id):
    """删除词云记录和对应的图片文件"""
    conn = get_db_connection()
    if not conn:
        return False, "数据库连接失败"
    
    try:
        # 先查询记录获取图片路径
        cursor = conn.cursor()
        cursor.execute("SELECT image_path FROM wordcloud_records WHERE id = %s", (record_id,))
        result = cursor.fetchone()
        
        if not result:
            return False, f"未找到ID为{record_id}的词云记录"
        
        image_filename = result[0]
        
        # 删除数据库记录
        cursor.execute("DELETE FROM wordcloud_records WHERE id = %s", (record_id,))
        conn.commit()
        
        # 尝试删除图片文件
        try:
            # 获取项目根目录
            project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            assets_dir = os.path.join(project_root, 'fortend', 'weibo-dashboard', 'src', 'assets')
            image_path = os.path.join(assets_dir, image_filename)
            
            if os.path.exists(image_path):
                os.remove(image_path)
                logger.info(f"已删除词云图片: {image_path}")
            else:
                logger.warning(f"未找到词云图片: {image_path}")
        except Exception as e:
            logger.error(f"删除词云图片失败: {e}")
            return True, f"记录已删除，但删除图片失败: {str(e)}"
        
        logger.info(f"成功删除词云记录ID: {record_id}")
        return True, "词云记录删除成功"
    
    except Exception as e:
        conn.rollback()
        logger.error(f"删除词云记录失败: {e}")
        return False, f"删除词云记录失败: {str(e)}"
    
    finally:
        conn.close()

def generate_wordcloud_by_date(date_str):
    """根据指定日期生成词云"""
    try:
        filter_date = datetime.strptime(date_str, '%Y-%m-%d')
        start_date = filter_date.strftime('%Y-%m-%d 00:00:00')
        end_date = (filter_date + timedelta(days=1)).strftime('%Y-%m-%d 00:00:00')
        
        events = get_events_by_date(start_date, end_date)
        if not events:
            logger.warning(f"日期 {date_str} 没有事件数据")
            return None
        
        return generate_wordcloud(events, filter_date)
    
    except Exception as e:
        logger.error(f"生成词云失败: {e}")
        return None

def get_hot_words(start_date, end_date=None, top_n=20):
    """获取指定日期范围内的热门词汇"""
    try:
        events = get_events_by_date(start_date, end_date)
        if not events:
            return []
        
        # 合并所有文本
        combined_text = ' '.join(events)
        
        # 中文分词
        words = jieba.cut(combined_text)
        
        # 过滤停用词并统计
        word_counter = Counter([word for word in words if len(word) > 1 and word not in STOPWORDS])
        
        # 获取前N个高频词
        return word_counter.most_common(top_n)
    
    except Exception as e:
        logger.error(f"获取热门词汇失败: {e}")
        return []

if __name__ == "__main__":
    # 测试生成今日词云
    today = datetime.now().strftime('%Y-%m-%d')
    generate_wordcloud_by_date(today) 