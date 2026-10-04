from snownlp import SnowNLP
import pymysql
import pandas as pd
import matplotlib
import os
import matplotlib.pyplot as plt
import re
import json
import requests
import logging
import time
from openai import OpenAI

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
try:
    from dotenv import load_dotenv

    load_dotenv(os.path.join(PROJECT_ROOT, ".env"))
except ImportError:
    pass

matplotlib.use('Agg')
plt.rcParams['font.sans-serif'] = ['SimHei']    
plt.rcParams['axes.unicode_minus'] = False       

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# DeepSeek API密钥从本地环境变量读取，真实 key 不要提交到仓库
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")

def filter_emoji(text):
    """过滤掉文本中的HTML标签，但保留表情符号和所有文本内容"""
    # 过滤HTML表情标签 <img alt="[xxx]" title="[xxx]" src="...">
    html_emoji_pattern = re.compile(r'<img[^>]*alt="[^"]*"[^>]*>')
    filtered_text = html_emoji_pattern.sub('', text)
    
    # 过滤HTML链接标签 <a href="...">...</a>
    html_link_pattern = re.compile(r'<a[^>]*?>.*?</a>')
    filtered_text = html_link_pattern.sub('', filtered_text)
    
    # 过滤任何HTML标记
    html_tag_pattern = re.compile(r'<[^>]+>')
    filtered_text = html_tag_pattern.sub('', filtered_text)
    
    # 去除多余空格
    filtered_text = re.sub(r'\s+', ' ', filtered_text)
    filtered_text = filtered_text.strip(' \t\n\r')
    
    return filtered_text

def get_top_sentiment_comments_by_keyword(keyword, top_n=10):
    """获取关键词相关的最积极和最消极的评论"""
    try:
        # 确保sentiment_analysis目录存在
        output_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'sentiment_analysis')
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
            logger.info(f"创建输出目录: {output_dir}")
            
        conn = pymysql.connect(host='localhost', user='root', password='123456', db='weibo_data', charset='utf8mb4')
        cursor = conn.cursor()
        
        # 查询该关键词相关的所有评论
        query = """
            SELECT c.comment_id, c.content, c.user, p.post_id, p.content as post_content
            FROM comments c
            JOIN posts p ON c.post_id = p.post_id
            WHERE p.keyword = %s
        """
        logger.info(f"执行SQL查询: {query}, 参数: {keyword}")
        cursor.execute(query, (keyword,))
        
        comments_data = cursor.fetchall()
        logger.info(f"从数据库查询到 {len(comments_data)} 条评论")
        
        # 关闭数据库连接
        cursor.close()
        conn.close()
        
        if not comments_data:
            logger.warning(f"关键词 '{keyword}' 没有找到相关评论")
            return {"positive": [], "negative": []}
        
        # 评论情感分析
        positive_comments = []
        negative_comments = []
        neutral_comments = []
        
        # 记录最高得分和最低得分
        max_score = 0
        min_score = 1
        
        logger.info(f"开始对 {len(comments_data)} 条评论进行情感分析")
        processed_count = 0
        skipped_count = 0
        
        for comment_id, content, user, post_id, post_content in comments_data:
            try:
                # 过滤HTML标签
                if content is None:
                    skipped_count += 1
                    continue
                    
                filtered_content = filter_emoji(content)
                
                # 如果过滤后为空或字节小于10，则跳过
                if not filtered_content.strip() or len(filtered_content.encode('utf-8')) <= 10:
                    skipped_count += 1
                    continue
                
                # 情感分析
                score = SnowNLP(filtered_content).sentiments
                processed_count += 1
                
                # 将得分保留四位小数
                score = round(score, 4)
                
                # 更新最高和最低得分
                if score > max_score:
                    max_score = score
                if score < min_score:
                    min_score = score
                
                comment_info = {
                    "id": comment_id,
                    "content": filtered_content,  # 已过滤的内容
                    "score": score,
                    "user": user,
                    "post_id": post_id,
                    "post_content": post_content[:300] if post_content else ""  # 存储文章内容片段用于情感分析
                }
                
                # 根据得分分类
                if score > 0.6:  # 积极评论阈值
                    positive_comments.append(comment_info)
                elif score < 0.4:  # 消极评论阈值
                    negative_comments.append(comment_info)
                else:
                    neutral_comments.append(comment_info)
            except Exception as e:
                logger.error(f"分析评论 {comment_id} 情感时出错: {str(e)}")
        
        logger.info(f"情感分析完成: 处理了 {processed_count} 条评论，跳过了 {skipped_count} 条评论")
        logger.info(f"分析结果: 积极评论 {len(positive_comments)} 条, 消极评论 {len(negative_comments)} 条, 中立评论 {len(neutral_comments)} 条")
        logger.info(f"最高得分: {max_score}, 最低得分: {min_score}")
        
        if not positive_comments and not negative_comments:
            logger.warning("没有找到积极或消极评论，返回空结果")
            return {"positive": [], "negative": []}
            
        # 分别排序积极和消极评论（按情感分数）
        positive_comments.sort(key=lambda x: x["score"], reverse=True)
        negative_comments.sort(key=lambda x: x["score"])  # 消极评论从低到高排序
        
        # 对评论结果记录详细的分数分布，帮助调试
        all_positive_scores = [c["score"] for c in positive_comments]
        all_negative_scores = [c["score"] for c in negative_comments]
        logger.info(f"积极评论分数分布(前10个): {all_positive_scores[:10]}")
        logger.info(f"消极评论分数分布(前10个): {all_negative_scores[:10]}")
        
        # 选择所有得分最高的积极评论
        if positive_comments:
            # 获取所有评论中不同的分数，降序排列
            unique_scores = sorted(set(c["score"] for c in positive_comments), reverse=True)
            logger.info(f"积极评论不同的分数总共有{len(unique_scores)}种")
            
            # 如果评论条数少于10条，直接返回所有评论
            if len(positive_comments) <= top_n:
                filtered_positive = positive_comments
                logger.info(f"积极评论总数≤{top_n}条，返回所有评论: {len(filtered_positive)}条")
            else:
                # 找出前10名中最低的分数
                # 如果不同分数种类少于10，就取最后一种分数
                if len(unique_scores) < top_n:
                    threshold_score = unique_scores[-1]
                    logger.info(f"不同分数种类<{top_n}，使用最后一种分数作为阈值: {threshold_score}")
                else:
                    # 取第10个评论的分数作为阈值
                    threshold_score = round(positive_comments[top_n - 1]["score"], 4)
                    logger.info(f"取第{top_n}名分数作为阈值: {threshold_score}")
                
                # 选取所有得分大于等于阈值的评论
                filtered_positive = [c for c in positive_comments if round(c["score"], 4) >= threshold_score]
                logger.info(f"积极评论筛选结果: 阈值={threshold_score}, 筛选出{len(filtered_positive)}条")
        else:
            filtered_positive = []
            logger.info("没有找到积极评论")
        
        # 选择所有得分最低的消极评论
        if negative_comments:
            # 获取所有评论中不同的分数，升序排列
            unique_scores = sorted(set(c["score"] for c in negative_comments))
            logger.info(f"消极评论不同的分数总共有{len(unique_scores)}种")
            
            # 如果评论条数少于10条，直接返回所有评论
            if len(negative_comments) <= top_n:
                filtered_negative = negative_comments
                logger.info(f"消极评论总数≤{top_n}条，返回所有评论: {len(filtered_negative)}条")
            else:
                # 找出前10名中最高的分数
                # 如果不同分数种类少于10，就取最后一种分数
                if len(unique_scores) < top_n:
                    threshold_score = unique_scores[-1]
                    logger.info(f"不同分数种类<{top_n}，使用最后一种分数作为阈值: {threshold_score}")
                else:
                    # 取第10个评论的分数作为阈值
                    threshold_score = round(negative_comments[top_n - 1]["score"], 4)
                    logger.info(f"取第{top_n}名分数作为阈值: {threshold_score}")
                
                # 选取所有得分小于等于阈值的评论
                filtered_negative = [c for c in negative_comments if round(c["score"], 4) <= threshold_score]
                logger.info(f"消极评论筛选结果: 阈值={threshold_score}, 筛选出{len(filtered_negative)}条")
        else:
            filtered_negative = []
            logger.info("没有找到消极评论")
        
        logger.info(f"选择了 {len(filtered_positive)} 条积极评论")
        logger.info(f"选择了 {len(filtered_negative)} 条消极评论")
        
        # 对所有评论的得分保留4位小数
        for comment in filtered_positive:
            comment["score"] = round(comment["score"], 4)
        
        for comment in filtered_negative:
            comment["score"] = round(comment["score"], 4)
        
        # 使用DeepSeek API分析评论
        logger.info("开始使用DeepSeek API分析评论")
        positive_analysis = None
        negative_analysis = None
        
        # 只有在有积极评论时才分析
        if filtered_positive:
            try:
                positive_analysis = analyze_comments_with_deepseek(filtered_positive, "positive")
                logger.info(f"积极评论分析完成: {positive_analysis}")
            except Exception as e:
                logger.error(f"分析积极评论失败: {str(e)}")
                positive_analysis = {
                    "main_reasons": ["评分最高的积极评论主要体现了用户的正面情绪和认可"],
                    "content_relevance": "这些积极评论与话题内容具有较高的相关性"
                }
        
        # 只有在有消极评论时才分析
        if filtered_negative:
            try:
                negative_analysis = analyze_comments_with_deepseek(filtered_negative, "negative")
                logger.info(f"消极评论分析完成: {negative_analysis}")
            except Exception as e:
                logger.error(f"分析消极评论失败: {str(e)}")
                negative_analysis = {
                    "main_reasons": ["评分最低的消极评论主要反映了用户的负面情绪和批评"],
                    "content_relevance": "这些消极评论与话题内容具有较高的相关性"
                }
        
        # 返回所有符合条件的评论
        result_positive = filtered_positive
        result_negative = filtered_negative
        
        logger.info(f"处理完成: 最终选择积极评论{len(result_positive)}条, 消极评论{len(result_negative)}条")
        
        # 输出返回给前端的评论示例
        if result_positive:
            logger.info(f"返回给前端的积极评论示例: {result_positive[0]}")
        if result_negative:
            logger.info(f"返回给前端的消极评论示例: {result_negative[0]}")
            
        result = {
            "positive": result_positive,
            "negative": result_negative,
            "positive_analysis": positive_analysis,
            "negative_analysis": negative_analysis
        }
        
        return result
    
    except Exception as e:
        logger.error(f"获取情感评论失败: {str(e)}")
        # 打印详细的堆栈跟踪
        import traceback
        logger.error(traceback.format_exc())
        return {"positive": [], "negative": []}

def sentiment_distribution():
    conn = pymysql.connect(host='localhost', user='root', password='123456', db='weibo_data', charset='utf8mb4')
    cursor = conn.cursor()
    cursor.execute("SELECT content FROM comments")
    comments = [row[0] for row in cursor.fetchall()]
    conn.close()

    counts = {'positive': 0, 'neutral': 0, 'negative': 0}
    for text in comments:
        try:
            score = SnowNLP(text).sentiments
            print(f"Comment: {text}, Sentiment score: {score}")
            if score > 0.6:
                counts['positive'] += 1
            elif score < 0.4:
                counts['negative'] += 1
            else:
                counts['neutral'] += 1
        except Exception as e:
            print(f"Error processing comment: {e}")

    # 生成 sizes 列表，在这里定义
    labels = ['积极', '中立', '消极']
    sizes = [counts['positive'], counts['neutral'], counts['negative']]

    # 防止有 NaN，统一转成数字
    sizes = [0.5 if pd.isna(size) or size is None else size for size in sizes]
    sizes = [float(size) if isinstance(size, (int, float)) else 0.5 for size in sizes]

    # 绘制饼图
    import matplotlib.pyplot as plt

    # 省略分析部分...

    # 绘制情感分析饼图
    fig, ax = plt.subplots(figsize=(6, 6))
    colors = ['#66b3ff', '#99ff99', '#ff6666']
    patches, texts, autotexts = ax.pie(sizes, labels=labels, autopct='%1.1f%%',
                                       startangle=90, colors=colors)

    # 添加图例
    ax.legend(patches, labels, title="情感类别", loc="center left", bbox_to_anchor=(1, 0, 0.5, 1))
    ax.axis('equal')

    plt.tight_layout()
    # 获取当前文件所在目录路径
    current_dir = os.path.dirname(os.path.abspath(__file__))

    # 定义前端项目的 assets 目录路径
    assets_dir = os.path.join(current_dir, '..', 'fortend', 'weibo-dashboard', 'src', 'assets')
    # 使用绝对路径保存图片到 assets 目录
    sentiment_image_path = os.path.join(assets_dir, 'sentiment_pie.png')
    plt.savefig(sentiment_image_path)
    plt.close()

def sentiment_distribution_by_keyword(keyword):
    print(f"开始为关键词 '{keyword}' 生成情感分析图...")
    
    conn = pymysql.connect(host='localhost', user='root', password='123456', db='weibo_data', charset='utf8mb4')
    cursor = conn.cursor()
    cursor.execute("SELECT content FROM comments WHERE post_id IN (SELECT post_id FROM posts WHERE keyword = %s)", (keyword,))
    comments = [row[0] for row in cursor.fetchall()]
    conn.close()
    
    print(f"找到关键词 '{keyword}' 相关评论 {len(comments)} 条")

    counts = {'positive': 0, 'neutral': 0, 'negative': 0}
    for text in comments:
        try:
            score = SnowNLP(text).sentiments
            if score > 0.6:
                counts['positive'] += 1
            elif score < 0.4:
                counts['negative'] += 1
            else:
                counts['neutral'] += 1
        except Exception as e:
            print(f"Error processing comment: {e}")

    labels = ['积极', '中立', '消极']
    sizes = [counts['positive'], counts['neutral'], counts['negative']]

    sizes = [0.5 if pd.isna(size) or size is None else size for size in sizes]
    sizes = [float(size) if isinstance(size, (int, float)) else 0.5 for size in sizes]

    fig, ax = plt.subplots(figsize=(6, 6))
    colors = ['#66b3ff', '#99ff99', '#ff6666']
    
    # 在图表标题中显示关键词
    plt.title(f"关键词 '{keyword}' 的情感分析", fontsize=14)
    
    patches, texts, autotexts = ax.pie(sizes, labels=labels, autopct='%1.1f%%',
                                       startangle=90, colors=colors)

    ax.legend(patches, labels, title="情感类别", loc="center left", bbox_to_anchor=(1, 0, 0.5, 1))
    ax.axis('equal')
    plt.tight_layout()
    
    # 获取当前文件所在目录路径
    current_dir = os.path.dirname(os.path.abspath(__file__))

    # 定义前端项目的 assets 目录路径
    assets_dir = os.path.join(current_dir, '..', 'fortend', 'weibo-dashboard', 'src', 'assets')
    
    # 使用绝对路径保存图片到 assets 目录 - 统一使用固定文件名
    sentiment_image_path = os.path.join(assets_dir, 'sentiment_pie.png')
    plt.savefig(sentiment_image_path)
    plt.close()
    
    # 获取最积极和最消极的评论
    try:
        top_comments = get_top_sentiment_comments_by_keyword(keyword)
        positive_count = len(top_comments.get('positive', []))
        negative_count = len(top_comments.get('negative', []))
        print(f"获取到的评论数量: 积极评论 {positive_count} 条, 消极评论 {negative_count} 条")
        
        if positive_count == 0 and negative_count == 0:
            print("警告: 没有获取到任何评论，请检查数据和筛选逻辑")
    except Exception as e:
        print(f"获取评论时出错: {str(e)}")
        top_comments = {"positive": [], "negative": []}
    
    print(f"已生成关键词 '{keyword}' 的情感分析图")
    return sentiment_image_path, top_comments

def analyze_comments_with_deepseek(comments, comment_type):
    """使用DeepSeek API分析评论整体情感原因
    
    Args:
        comments: 要分析的评论列表，每个评论是一个字典
        comment_type: 评论类型，"positive"或"negative"
    
    Returns:
        分析结果字典
    """
    try:
        # 创建OpenAI客户端，连接到DeepSeek API
        client = OpenAI(api_key=DEEPSEEK_API_KEY, base_url="https://api.deepseek.com")
        
        # 准备评论内容
        comments_text = "\n".join([f"用户: {c.get('user', '匿名')}, 评论: {c.get('content', '')}" for c in comments[:100]])
        
        # 根据评论类型设置提示词
        if comment_type == "positive":
            prompt = f"""分析以下积极评论（情感得分较高），总结出这些评论积极的主要原因（至少3点）和评论与话题的相关性：

{comments_text}

请用中文回答，并按以下JSON格式输出：
{{
    "main_reasons": ["原因1", "原因2", "原因3", ...],
    "content_relevance": "相关性分析"
}}
"""
        else:
            prompt = f"""分析以下消极评论（情感得分较低），总结出这些评论消极的主要原因（至少3点）和评论与话题的相关性：

{comments_text}

请用中文回答，并按以下JSON格式输出：
{{
    "main_reasons": ["原因1", "原因2", "原因3", ...],
    "content_relevance": "相关性分析"
}}
"""
        
        logger.info(f"发送{comment_type}评论到DeepSeek API进行分析")
        
        # 调用DeepSeek API
        response = client.chat.completions.create(
            model="deepseek-chat",
            messages=[
                {"role": "system", "content": "你是一个专业的情感分析助手，擅长分析微博评论的情感倾向和原因"},
                {"role": "user", "content": prompt}
            ],
            stream=False
        )
        
        # 获取API返回的内容
        result = response.choices[0].message.content
        logger.info(f"DeepSeek API返回的{comment_type}评论分析: {result[:100]}...")
        
        # 尝试解析JSON
        try:
            # 防止返回非JSON格式内容
            if not result.strip().startswith('{'):
                # 尝试在内容中查找JSON部分
                json_start = result.find('{')
                json_end = result.rfind('}') + 1
                if json_start >= 0 and json_end > json_start:
                    result = result[json_start:json_end]
            
            analysis = json.loads(result)
            logger.info(f"成功解析{comment_type}评论分析JSON")
            return analysis
        except json.JSONDecodeError as e:
            logger.error(f"解析DeepSeek API返回的JSON失败: {str(e)}")
            # 如果无法解析JSON，返回手动提取的结果
            main_reasons = []
            content_relevance = ""
            
            # 尝试手动提取原因和相关性
            if "main_reasons" in result:
                # 查找原因列表
                import re
                reasons = re.findall(r'"main_reasons":\s*\[(.*?)\]', result, re.DOTALL)
                if reasons:
                    # 提取引号内的内容作为原因
                    main_reasons = re.findall(r'"(.*?)"', reasons[0])
            
            if "content_relevance" in result:
                # 查找相关性内容
                relevance = re.findall(r'"content_relevance":\s*"(.*?)"', result, re.DOTALL)
                if relevance:
                    content_relevance = relevance[0]
            
            # 如果仍然无法提取，使用默认值
            if not main_reasons:
                if comment_type == "positive":
                    main_reasons = ["用户表达了明确的满意和认可", "评论中使用了大量积极词汇", "评论者对内容持支持态度"]
                else:
                    main_reasons = ["用户表达了不满和批评", "评论中使用了消极词汇", "评论者对内容持反对态度"]
            
            if not content_relevance:
                content_relevance = "评论与话题相关，直接针对内容进行评价"
            
            return {
                "main_reasons": main_reasons,
                "content_relevance": content_relevance
            }
            
    except Exception as e:
        logger.error(f"调用DeepSeek API分析{comment_type}评论失败: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        
        # 返回默认分析结果
        if comment_type == "positive":
            return {
                "main_reasons": ["用户表达了明确的满意和认可", "评论中使用了大量积极词汇", "评论者对内容持支持态度"],
                "content_relevance": "评论与话题相关，直接针对内容进行评价"
            }
        else:
            return {
                "main_reasons": ["用户表达了不满和批评", "评论中使用了消极词汇", "评论者对内容持反对态度"],
                "content_relevance": "评论与话题相关，直接针对内容进行评价"
            }

if __name__ == '__main__':
    # 绘制柱状图
    sentiment_distribution()
