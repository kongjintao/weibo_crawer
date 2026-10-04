from flask import Flask, request, jsonify, send_from_directory
from flask_login import LoginManager, login_user, login_required, logout_user, UserMixin, current_user
from werkzeug.security import check_password_hash, generate_password_hash
import pymysql
import os
import json
import subprocess
import threading
import pandas as pd
from flask_cors import CORS
import sys
import requests

# 强制使用UTF-8编码，解决中文和特殊字符问题
os.environ["PYTHONIOENCODING"] = "utf-8"
sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')

app = Flask(__name__)
CORS(app, supports_credentials=True)
app.secret_key = 'your_secret_key'

login_manager = LoginManager()
login_manager.init_app(app)

spider_process = None  # 爬虫子进程
hot_events_process = None  # 热门事件爬虫子进程

class AdminUser(UserMixin):
    def __init__(self, id, username, password_hash):
        self.id = id
        self.username = username
        self.password_hash = password_hash

@login_manager.user_loader
def load_user(user_id):
    conn = pymysql.connect(host='localhost', user='root', password='123456', db='weibo_data')
    cursor = conn.cursor()
    cursor.execute("SELECT id, username, password FROM admin_users WHERE id=%s", (user_id,))
    record = cursor.fetchone()
    conn.close()
    if record:
        return AdminUser(record[0], record[1], record[2])
    return None

# ------------------ 登录 登出 ------------------

@app.route('/api/login', methods=['POST'])
def api_login():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')

    conn = pymysql.connect(host='localhost', user='root', password='123456', db='weibo_data')
    cursor = conn.cursor()
    cursor.execute("SELECT id, username, password FROM admin_users WHERE username=%s", (username,))
    record = cursor.fetchone()
    conn.close()

    if record and check_password_hash(record[2], password):
        login_user(AdminUser(record[0], record[1], record[2]))
        return jsonify({"status": "success", "user": {"id": record[0], "username": record[1]}})
    else:
        return jsonify({"status": "error", "message": "用户名或密码错误"}), 401

@app.route('/api/logout', methods=['POST'])
@login_required
def api_logout():
    logout_user()
    return jsonify({"status": "success"})

@app.route('/api/auth-status')
def api_auth_status():
    if current_user.is_authenticated:
        return jsonify({"authenticated": True, "username": current_user.username, "isAdmin": current_user.username == 'admin'})
    else:
        return jsonify({"authenticated": False})

# ------------------ 首页 Dashboard ------------------

@app.route('/api/post-counts')
@login_required
def api_post_counts():
    from utils.analysis import get_post_count_per_keyword
    return jsonify(get_post_count_per_keyword())

@app.route('/api/keywords')
@login_required
def api_keywords():
    from utils.analysis import get_post_count_per_keyword
    post_counts = get_post_count_per_keyword()
    return jsonify(list(post_counts.keys()))

# ------------------ 生成图表 ------------------

@app.route('/api/generate-hotness', methods=['POST'])
@login_required
def api_generate_hotness():
    from utils.analysis import get_hotness_data, draw_hotness_bar
    draw_hotness_bar(get_hotness_data())
    return jsonify({"status": "success"})

@app.route('/api/generate-sentiment', methods=['POST'])
@login_required
def api_generate_sentiment():
    data = request.get_json()
    keyword = data.get('keyword')
    if not keyword:
        app.logger.error("生成情感分析图失败：未提供关键词")
        return jsonify({"status": "error", "message": "缺少关键词"}), 400
    
    app.logger.info(f"开始为关键词 '{keyword}' 生成情感分析图...")
    
    try:
        from utils.sentiment_analysis import sentiment_distribution_by_keyword
        result, top_comments = sentiment_distribution_by_keyword(keyword)
        
        # 提取文件名部分
        image_filename = os.path.basename(result)
        app.logger.info(f"成功生成关键词 '{keyword}' 的情感分析图: {image_filename}")
        
        # 添加详细的日志记录
        positive_count = len(top_comments.get('positive', []))
        negative_count = len(top_comments.get('negative', []))
        app.logger.info(f"从情感分析接收到: 积极评论 {positive_count} 条, 消极评论 {negative_count} 条")
        
        # 记录分析结果
        has_positive_analysis = 'positive_analysis' in top_comments and top_comments['positive_analysis'] is not None
        has_negative_analysis = 'negative_analysis' in top_comments and top_comments['negative_analysis'] is not None
        
        if has_positive_analysis:
            app.logger.info(f"收到积极评论分析结果: {top_comments['positive_analysis']}")
        
        if has_negative_analysis:
            app.logger.info(f"收到消极评论分析结果: {top_comments['negative_analysis']}")
        
        # 记录评论示例，帮助调试
        if positive_count > 0:
            first_positive = top_comments['positive'][0]
            app.logger.info(f"积极评论示例: id={first_positive.get('id')}, 用户={first_positive.get('user')}, 得分={first_positive.get('score')}")
        if negative_count > 0:
            first_negative = top_comments['negative'][0]
            app.logger.info(f"消极评论示例: id={first_negative.get('id')}, 用户={first_negative.get('user')}, 得分={first_negative.get('score')}")
        
        # 检查API过滤状态
        response_data = {
            "status": "success", 
            "message": f"成功生成关键词 '{keyword}' 的情感分析图",
            "image": image_filename,
            "top_comments": top_comments
        }
        
        # 检查是否使用了原始评论（API过滤失败）
        if hasattr(top_comments, 'get') and top_comments.get('api_failed', False):
            response_data["warning"] = "由于API过滤失败，显示的是原始过滤后评论，可能包含部分无意义内容"
            app.logger.warning("API过滤失败，返回原始过滤后评论")
        
        return jsonify(response_data)
    except Exception as e:
        app.logger.error(f"生成情感分析图失败: {str(e)}")
        return jsonify({"status": "error", "message": f"生成情感分析图失败: {str(e)}"}), 500

# ------------------ 数据库管理 Posts ------------------

@app.route('/api/posts', methods=['GET'])
@login_required
def api_get_posts():
    keyword = request.args.get('keyword')
    reposts = request.args.get('reposts')
    comments = request.args.get('comments')
    likes = request.args.get('likes')

    query = 'SELECT post_id, keyword, user, content, reposts, comments, likes, created_at FROM posts WHERE 1=1'
    params = []
    if keyword:
        query += ' AND keyword LIKE %s'
        params.append(f'%{keyword}%')
    if reposts:
        query += ' AND reposts >= %s'
        params.append(reposts)
    if comments:
        query += ' AND comments >= %s'
        params.append(comments)
    if likes:
        query += ' AND likes >= %s'
        params.append(likes)

    conn = pymysql.connect(host='localhost', user='root', password='123456', db='weibo_data')
    df = pd.read_sql(query, conn, params=params)
    conn.close()

    return jsonify(df.to_dict(orient='records'))

@app.route('/api/posts/<post_id>', methods=['DELETE'])
@login_required
def api_delete_post(post_id):
    conn = pymysql.connect(host='localhost', user='root', password='123456', db='weibo_data')
    cursor = conn.cursor()
    cursor.execute('DELETE FROM comments WHERE post_id = %s', (post_id,))
    cursor.execute('DELETE FROM posts WHERE post_id = %s', (post_id,))
    conn.commit()
    conn.close()
    return jsonify({"status": "success", "message": "删除成功"})

# ------------------ 评论管理 ------------------

@app.route('/api/posts/<post_id>/comments', methods=['GET'])
@login_required
def api_get_comments(post_id):
    conn = pymysql.connect(host='localhost', user='root', password='123456', db='weibo_data')
    df = pd.read_sql('SELECT comment_id, user, content, created_at FROM comments WHERE post_id = %s', conn, params=(post_id,))
    conn.close()
    return jsonify(df.to_dict(orient='records'))

@app.route('/api/comments/<comment_id>', methods=['DELETE'])
@login_required
def api_delete_comment(comment_id):
    conn = pymysql.connect(host='localhost', user='root', password='123456', db='weibo_data')
    cursor = conn.cursor()
    cursor.execute('DELETE FROM comments WHERE comment_id = %s', (comment_id,))
    conn.commit()
    conn.close()
    return jsonify({"status": "success", "message": "评论删除成功"})

# ------------------ 爬虫控制 ------------------

@app.route('/api/spider/status', methods=['GET'])
@login_required
def api_spider_status():
    status_path = os.path.join(os.path.dirname(__file__), 'spider_status.json')
    config_path = os.path.join(os.path.dirname(__file__), 'utils/spider_config.json')

    # 读取状态文件，避免与check_spider_alive的判断逻辑冲突
    status = {"status": "unknown"}
    if os.path.exists(status_path):
        try:
            with open(status_path, 'r', encoding='utf-8') as f:
                status = json.load(f)
        except Exception as e:
            app.logger.error(f"读取爬虫状态文件失败: {str(e)}")

    # 如果未找到文件，则创建默认状态，但不检查进程状态
    if not os.path.exists(status_path):
        try:
            status = {"status": "unknown"}
            with open(status_path, 'w', encoding='utf-8') as f:
                json.dump(status, f)
            app.logger.info(f"创建爬虫状态文件: {status}")
        except Exception as e:
            app.logger.error(f"创建爬虫状态文件失败: {str(e)}")

    # 读取配置文件
    config = {"keywords": []}
    if os.path.exists(config_path):
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
        except Exception as e:
            app.logger.error(f"读取配置文件失败: {str(e)}")

    return jsonify({"spider_status": status, "config": config})

@app.route('/api/spider/config', methods=['PUT'])
@login_required
def api_update_spider_config():
    try:
        data = request.get_json()
        app.logger.info(f"收到配置更新请求: {data}")
        
        # 确保 utils 目录存在
        utils_dir = os.path.join(os.path.dirname(__file__), "utils")
        if not os.path.exists(utils_dir):
            os.makedirs(utils_dir)
            app.logger.info(f"已创建utils目录: {utils_dir}")
        
        config_path = os.path.join(utils_dir, "spider_config.json")
        
        # 备份旧配置（如果存在）
        if os.path.exists(config_path):
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    old_config = json.load(f)
                
                backup_path = f"{config_path}.bak"
                with open(backup_path, 'w', encoding='utf-8') as f:
                    json.dump(old_config, f, ensure_ascii=False, indent=4)
                app.logger.info(f"已备份旧配置到: {backup_path}")
            except Exception as e:
                app.logger.warning(f"备份旧配置失败: {str(e)}")
        
        # 写入新配置
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=4)
            
        app.logger.info(f"配置已保存到: {config_path}")
        return jsonify({"status": "success", "message": "配置保存成功"})
    
    except Exception as e:
        error_msg = f"保存配置失败: {str(e)}"
        app.logger.error(error_msg)
        return jsonify({"status": "error", "message": error_msg}), 500

@app.route('/api/spider/control', methods=['POST'])
@login_required
def api_control_spider():
    global spider_process
    action = request.get_json().get('action')

    if action == 'start':
        if spider_process and spider_process.poll() is None:
            return jsonify({"status": "error", "message": "爬虫已在运行"}), 400
        
        # 先创建爬虫状态文件，设置为running
        status_path = os.path.join(os.path.dirname(__file__), 'spider_status.json')
        try:
            with open(status_path, 'w', encoding='utf-8') as f:
                json.dump({"status": "running"}, f)
            app.logger.info("已更新爬虫状态为running")
        except Exception as e:
            app.logger.error(f"更新爬虫状态文件失败: {str(e)}")
        
        # 设置环境变量
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        
        # 启动爬虫进程
        try:
            spider_process = subprocess.Popen(
                [sys.executable, '-m', 'scrapy', 'crawl', 'weibo'],
                cwd=os.path.join(os.path.dirname(__file__), 'weibo'),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding='utf-8',
                env=env
            )
            app.logger.info("爬虫进程已启动")
            
            # 创建一个线程来监控爬虫进程
            def monitor_process():
                spider_process.wait()
                # 爬虫结束后，更新状态
                try:
                    with open(status_path, 'w', encoding='utf-8') as f:
                        json.dump({"status": "completed"}, f)
                    app.logger.info("爬虫已结束，状态更新为completed")
                except Exception as e:
                    app.logger.error(f"更新爬虫结束状态失败: {str(e)}")
            
            # 启动监控线程
            monitor_thread = threading.Thread(target=monitor_process)
            monitor_thread.daemon = True
            monitor_thread.start()
            
            return jsonify({"status": "success", "message": "爬虫启动成功"})
        except Exception as e:
            app.logger.error(f"启动爬虫失败: {str(e)}")
            # 更新状态为错误
            try:
                with open(status_path, 'w', encoding='utf-8') as f:
                    json.dump({"status": "error"}, f)
            except:
                pass
            return jsonify({"status": "error", "message": f"启动爬虫失败: {str(e)}"}), 500

    if action == 'stop':
        if not spider_process:
            # 更新状态文件，确保前端能正确显示
            status_path = os.path.join(os.path.dirname(__file__), 'spider_status.json')
            try:
                with open(status_path, 'w', encoding='utf-8') as f:
                    json.dump({"status": "stopped"}, f)
            except Exception as e:
                app.logger.error(f"更新爬虫状态失败: {str(e)}")
            return jsonify({"status": "error", "message": "没有运行的爬虫"}), 400
            
        if spider_process.poll() is None:  # 进程还在运行
            try:
                spider_process.terminate()
                app.logger.info("已终止爬虫进程")
                
                # 更新状态为stopped
                status_path = os.path.join(os.path.dirname(__file__), 'spider_status.json')
                with open(status_path, 'w', encoding='utf-8') as f:
                    json.dump({"status": "stopped"}, f)
                
                return jsonify({"status": "success", "message": "爬虫停止成功"})
            except Exception as e:
                app.logger.error(f"停止爬虫失败: {str(e)}")
                return jsonify({"status": "error", "message": f"停止爬虫失败: {str(e)}"}), 500
        else:
            # 爬虫已经停止了
            status_path = os.path.join(os.path.dirname(__file__), 'spider_status.json')
            try:
                with open(status_path, 'w', encoding='utf-8') as f:
                    json.dump({"status": "stopped"}, f)
            except Exception as e:
                app.logger.error(f"更新爬虫状态失败: {str(e)}")
            return jsonify({"status": "success", "message": "爬虫已经停止"})

    if action == 'force_stop':
        # 强制终止所有scrapy相关的Python进程
        try:
            # Windows平台
            if os.name == 'nt':
                # 先尝试终止当前控制的进程
                if spider_process and spider_process.poll() is None:
                    spider_process.terminate()
                
                # 查找所有scrapy相关进程
                find_cmd = 'wmic process where "name=\'python.exe\' and commandline like \'%scrapy%\'" get processid'
                result = subprocess.run(find_cmd, shell=True, capture_output=True, text=True)
                if result.returncode == 0:
                    lines = result.stdout.strip().split('\n')
                    for line in lines[1:]:  # 跳过标题行
                        pid = line.strip()
                        if pid.isdigit():
                            kill_cmd = f'taskkill /F /PID {pid}'
                            subprocess.run(kill_cmd, shell=True)
                            app.logger.info(f"强制终止了PID为{pid}的爬虫进程")
            
            # Linux/Mac平台
            else:
                # 先尝试终止当前控制的进程
                if spider_process and spider_process.poll() is None:
                    spider_process.terminate()
                
                # 查找并终止所有scrapy相关进程
                kill_cmd = "pkill -f 'scrapy crawl'"
                subprocess.run(kill_cmd, shell=True)
            
            # 更新状态为stopped
            status_path = os.path.join(os.path.dirname(__file__), 'spider_status.json')
            with open(status_path, 'w', encoding='utf-8') as f:
                json.dump({"status": "stopped"}, f)
            
            return jsonify({"status": "success", "message": "已强制终止所有爬虫进程"})
            
        except Exception as e:
            app.logger.error(f"强制停止爬虫失败: {str(e)}")
            return jsonify({"status": "error", "message": f"强制停止爬虫失败: {str(e)}"}), 500

@app.route('/api/update-cookie', methods=['POST'])
@login_required
def update_cookie():
    data = request.get_json()
    sub = data.get('SUB')
    subp = data.get('SUBP')

    if not sub or not subp:
        return jsonify({"status": "error", "message": "SUB 或 SUBP 不能为空"}), 400

    cookie_path = os.path.join(os.path.dirname(__file__), 'utils', 'cookie_config.json')
    with open(cookie_path, 'w', encoding='utf-8') as f:
        json.dump({"SUB": sub, "SUBP": subp}, f, ensure_ascii=False, indent=2)

    return jsonify({"status": "success", "message": "Cookie 已更新"})

@app.route('/api/update-kimi-api', methods=['POST'])
@login_required
def update_kimi_api():
    """更新Moonshot API密钥"""
    data = request.get_json()
    api_key = data.get('api_key')
    
    if not api_key:
        return jsonify({"status": "error", "message": "API密钥不能为空"}), 400
    
    try:
        # 导入更新脚本
        sys.path.append(os.path.join(os.path.dirname(__file__), 'utils'))
        from update_api_key import update_api_key_in_file, update_api_key_in_env
        
        # 更新sentiment_analysis.py中的API密钥
        file_path = os.path.join(os.path.dirname(__file__), 'utils', 'sentiment_analysis.py')
        file_updated = update_api_key_in_file(file_path, api_key)
        
        # 更新环境变量
        env_updated = update_api_key_in_env()
        
        # 设置当前进程的环境变量，便于立即生效
        os.environ['KIMI_API_KEY'] = api_key
        
        if file_updated or env_updated:
            return jsonify({"status": "success", "message": "Moonshot API密钥已更新"})
        else:
            return jsonify({"status": "error", "message": "API密钥更新失败，请检查日志"}), 500
    
    except Exception as e:
        app.logger.error(f"更新Moonshot API密钥失败: {str(e)}")
        return jsonify({"status": "error", "message": f"更新失败: {str(e)}"}), 500

@app.route('/api/get_cookie_config', methods=['GET'])
@login_required
def get_cookie_config():
    """获取当前cookie配置"""
    cookie_path = os.path.join(os.path.dirname(__file__), 'utils', 'cookie_config.json')
    if not os.path.exists(cookie_path):
        return jsonify({"status": "error", "message": "Cookie配置文件不存在"}), 404
    
    try:
        with open(cookie_path, 'r', encoding='utf-8') as f:
            cookie_data = json.load(f)
        return jsonify(cookie_data)
    except Exception as e:
        app.logger.error(f"读取Cookie配置失败: {str(e)}")
        return jsonify({"status": "error", "message": f"读取Cookie配置失败: {str(e)}"}), 500

# ------------------ 管理员管理 ------------------

@app.route('/api/admins', methods=['GET'])
@login_required
def api_get_admins():
    if current_user.username != 'admin':
        return jsonify({"status": "error", "message": "权限不足"}), 403
    conn = pymysql.connect(host='localhost', user='root', password='123456', db='weibo_data')
    df = pd.read_sql("SELECT id, username FROM admin_users", conn)
    conn.close()
    return jsonify(df.to_dict(orient='records'))

@app.route('/api/admins', methods=['POST'])
@login_required
def api_create_admin():
    if current_user.username != 'admin':
        return jsonify({"status": "error", "message": "权限不足"}), 403

    data = request.get_json()
    username = data.get('username')
    password = data.get('password')

    conn = pymysql.connect(host='localhost', user='root', password='123456', db='weibo_data')
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM admin_users WHERE username=%s", (username,))
    if cursor.fetchone():
        return jsonify({"status": "error", "message": "用户名已存在"}), 400

    hashed_password = generate_password_hash(password)
    cursor.execute("INSERT INTO admin_users (username, password) VALUES (%s, %s)", (username, hashed_password))
    conn.commit()
    conn.close()

    return jsonify({"status": "success", "message": "管理员添加成功"})

@app.route('/api/admins/<admin_id>', methods=['DELETE'])
@login_required
def api_delete_admin(admin_id):
    if current_user.username != 'admin':
        return jsonify({"status": "error", "message": "权限不足"}), 403

    conn = pymysql.connect(host='localhost', user='root', password='123456', db='weibo_data')
    cursor = conn.cursor()

    cursor.execute("SELECT username FROM admin_users WHERE id=%s", (admin_id,))
    record = cursor.fetchone()
    if record and record[0] == 'admin':
        return jsonify({"status": "error", "message": "无法删除超级管理员"}), 400

    cursor.execute("DELETE FROM admin_users WHERE id=%s", (admin_id,))
    conn.commit()
    conn.close()
    return jsonify({"status": "success", "message": "管理员删除成功"})

# ------------------ 爬虫实时数据 ------------------
@app.route('/api/get_log')
@login_required
def get_log():
    log_path = os.path.join(os.path.dirname(__file__), 'utils', 'spider.log')
    try:
        if not os.path.exists(log_path):
            app.logger.warning(f"日志文件不存在: {log_path}")
            return "暂无日志记录。（日志文件不存在）"
        
        # 尝试读取日志文件（注意处理编码问题）
        log_content = None
        
        # 首先尝试以二进制模式读取前几个字节，检查是否有BOM标记
        with open(log_path, 'rb') as f:
            header = f.read(4)  # 读取前4个字节
        
        encoding = 'utf-8'
        if header.startswith(b'\xef\xbb\xbf'):  # UTF-8 BOM
            encoding = 'utf-8-sig'
        elif header.startswith(b'\xff\xfe'):  # UTF-16 LE BOM
            encoding = 'utf-16-le'
        elif header.startswith(b'\xfe\xff'):  # UTF-16 BE BOM
            encoding = 'utf-16-be'
        
        # 尝试使用检测到的编码打开文件
        try:
            with open(log_path, 'r', encoding=encoding) as f:
                lines = f.readlines()
                log_content = "".join(lines[-1000:])  # 只返回最后1000行
        except UnicodeDecodeError:
            # 如果失败，尝试其他编码
            encodings = ['utf-8', 'gbk', 'gb2312', 'latin-1']
            for enc in encodings:
                if enc != encoding:  # 跳过已尝试的编码
                    try:
                        with open(log_path, 'r', encoding=enc) as f:
                            lines = f.readlines()
                            log_content = "".join(lines[-1000:])
                        break
                    except UnicodeDecodeError:
                        continue
        
        # 如果所有尝试都失败，则以二进制模式读取并尝试转换
        if log_content is None:
            with open(log_path, 'rb') as f:
                binary_data = f.read()
                try:
                    # 使用chardet检测编码
                    try:
                        import chardet
                        detected = chardet.detect(binary_data)
                        detected_encoding = detected['encoding']
                        if detected_encoding:
                            log_content = binary_data.decode(detected_encoding, errors='replace')
                        else:
                            log_content = binary_data.decode('latin-1', errors='replace')
                    except (ImportError, Exception):
                        # 如果没有chardet或检测失败，使用latin-1（可处理任何字节）
                        log_content = binary_data.decode('latin-1', errors='replace')
                except Exception as e:
                    log_content = f"日志解码失败: {str(e)}"
        
        if log_content:
            return log_content
        else:
            return "日志内容为空或读取失败"
    
    except Exception as e:
        app.logger.error(f"读取日志文件失败: {str(e)}")
        return f"读取日志失败: {str(e)}"

@app.route('/api/get_progress')
@login_required
def get_progress():
    config_path = os.path.join(os.path.dirname(__file__), 'utils', 'spider_config.json')
    keywords = []
    if os.path.exists(config_path):
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
            keywords = config.get('keywords', [])

    progress_path = os.path.join(os.path.dirname(__file__), 'utils', 'progress.json')
    progress = {}
    if os.path.exists(progress_path):
        with open(progress_path, 'r', encoding='utf-8') as f:
            all_progress = json.load(f)
            for kw in keywords:
                if kw in all_progress:
                    progress[kw] = all_progress[kw]

    return jsonify(progress)



# ------------------ 热门事件爬虫控制 ------------------
@app.route('/api/hot_events/status', methods=['GET'])
@login_required
def api_hot_events_status():
    status_path = os.path.join(os.path.dirname(__file__), 'hot_events_status.json')
    
    status = {"status": "unknown"}
    if os.path.exists(status_path):
        with open(status_path, 'r', encoding='utf-8') as f:
            status = json.load(f)
            
    return jsonify({"hot_events_status": status})

@app.route('/api/hot_events/control', methods=['POST'])
@login_required
def api_control_hot_events():
    global hot_events_process
    action = request.get_json().get('action')

    if action == 'start':
        if hot_events_process and hot_events_process.poll() is None:
            return jsonify({"status": "error", "message": "热门事件爬虫已在运行"}), 400
        
        # 设置环境变量
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        
        hot_events_process = subprocess.Popen(
            [sys.executable, '-m', 'scrapy', 'crawl', 'hot_events_spider'],
            cwd=os.path.join(os.path.dirname(__file__), 'hot_events'),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding='utf-8',
            env=env
        )
        return jsonify({"status": "success", "message": "热门事件爬虫启动成功"})

    if action == 'stop':
        if hot_events_process and hot_events_process.poll() is None:
            hot_events_process.terminate()
            return jsonify({"status": "success", "message": "热门事件爬虫停止成功"})
        return jsonify({"status": "error", "message": "没有运行的热门事件爬虫"}), 400

@app.route('/api/hot_events/log', methods=['GET'])
@login_required
def api_hot_events_log():
    log_path = os.path.join(os.path.dirname(__file__), 'utils', 'hot_events.log')
    try:
        with open(log_path, 'r', encoding='utf-8') as f:
            return f.read()
    except:
        return "暂无热门事件爬虫日志记录。"

@app.route('/api/hot_events', methods=['GET'])
@login_required
def api_get_hot_events():
    limit = request.args.get('limit', default=20, type=int)
    category = request.args.get('category')
    
    query = 'SELECT event_id, title, rank, hot_value, category, url, content, created_at FROM hot_events WHERE 1=1'
    params = []
    
    if category:
        query += ' AND category = %s'
        params.append(category)
        
    query += ' ORDER BY created_at DESC, hot_value DESC LIMIT %s'
    params.append(limit)
    
    conn = pymysql.connect(host='localhost', user='root', password='123456', db='weibo_data')
    df = pd.read_sql(query, conn, params=params)
    conn.close()
    
    return jsonify(df.to_dict(orient='records'))

# ------------------ 词云分析 ------------------
@app.route('/api/wordcloud/generate', methods=['POST'])
@login_required
def api_generate_wordcloud():
    data = request.get_json()
    date = data.get('date')
    
    if not date:
        return jsonify({"status": "error", "message": "缺少日期参数"}), 400
    
    from utils.wordcloud_analysis import generate_wordcloud_by_date
    
    result = generate_wordcloud_by_date(date)
    
    if result:
        return jsonify({
            "status": "success", 
            "message": "词云生成成功", 
            "image_path": os.path.basename(result)
        })
    else:
        return jsonify({"status": "error", "message": "词云生成失败，可能是选择的日期没有数据"}), 400

@app.route('/api/wordcloud/records', methods=['GET'])
@login_required
def api_get_wordcloud_records():
    from utils.wordcloud_analysis import get_wordcloud_records
    records = get_wordcloud_records()
    return jsonify(records)

@app.route('/api/wordcloud/delete/<int:record_id>', methods=['DELETE'])
@login_required
def api_delete_wordcloud(record_id):
    from utils.wordcloud_analysis import delete_wordcloud_record
    
    success, message = delete_wordcloud_record(record_id)
    
    if success:
        return jsonify({"status": "success", "message": message})
    else:
        return jsonify({"status": "error", "message": message}), 400

# ------------------ 关键词管理 ------------------
@app.route('/api/keywords/stats', methods=['GET'])
@login_required
def api_get_keyword_stats():
    conn = pymysql.connect(host='localhost', user='root', password='123456', db='weibo_data')
    
    try:
        # 获取所有关键词统计
        query = """
        SELECT 
            posts.keyword, 
            COUNT(DISTINCT posts.post_id) as post_count,
            COUNT(DISTINCT comments.comment_id) as comment_count,
            MAX(posts.crawl_time) as last_crawled
        FROM 
            posts 
        LEFT JOIN 
            comments ON posts.post_id = comments.post_id
        GROUP BY 
            posts.keyword
        ORDER BY 
            posts.keyword
        """
        df = pd.read_sql(query, conn)
        
        # 获取总数统计
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(DISTINCT keyword) FROM posts")
        total_keywords = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM posts")
        total_posts = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM comments")
        total_comments = cursor.fetchone()[0]
        
        return jsonify({
            "keywords": df.to_dict(orient='records'),
            "total_keywords": total_keywords,
            "total_posts": total_posts,
            "total_comments": total_comments
        })
    
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500
    
    finally:
        conn.close()

@app.route('/api/keywords/<keyword>', methods=['DELETE'])
@login_required
def api_delete_keyword(keyword):
    conn = None
    cursor = None
    result = {"status": "success", "message": f"已删除关键词 '{keyword}' 的所有相关数据"}
    
    try:
        conn = pymysql.connect(host='localhost', user='root', password='123456', db='weibo_data')
        cursor = conn.cursor()
        
        # 先获取与关键词相关的所有post_id
        cursor.execute("SELECT post_id FROM posts WHERE keyword = %s", (keyword,))
        post_ids = [row[0] for row in cursor.fetchall()]
        app.logger.info(f"找到关键词 '{keyword}' 相关的帖子数量: {len(post_ids)}")
        
        # 删除相关评论
        deleted_comments = 0
        if post_ids:
            try:
                # 使用参数化IN语句需要特殊处理
                format_strings = ','.join(['%s'] * len(post_ids))
                delete_comments_sql = f"DELETE FROM comments WHERE post_id IN ({format_strings})"
                cursor.execute(delete_comments_sql, post_ids)
                deleted_comments = cursor.rowcount
                app.logger.info(f"已删除关键词 '{keyword}' 相关的评论数量: {deleted_comments}")
            except Exception as e:
                app.logger.error(f"删除评论失败: {str(e)}")
                result["warnings"] = result.get("warnings", []) + [f"删除评论失败: {str(e)}"]
        
        # 删除相关微博
        deleted_posts = 0
        try:
            cursor.execute("DELETE FROM posts WHERE keyword = %s", (keyword,))
            deleted_posts = cursor.rowcount
            app.logger.info(f"已删除关键词 '{keyword}' 相关的微博数量: {deleted_posts}")
        except Exception as e:
            app.logger.error(f"删除微博失败: {str(e)}")
            result["warnings"] = result.get("warnings", []) + [f"删除微博失败: {str(e)}"]
            raise  # 微博删除失败是严重错误，需要立即终止并回滚
        
        # 处理进度文件
        updated_files = []
        
        # 更新progress.json，从中移除该关键词
        progress_path = os.path.join(os.path.dirname(__file__), 'utils', 'progress.json')
        if os.path.exists(progress_path):
            try:
                # 先读取旧文件
                with open(progress_path, 'r', encoding='utf-8') as f:
                    progress = json.load(f)
                
                # 备份原始文件
                backup_path = f"{progress_path}.bak"
                with open(backup_path, 'w', encoding='utf-8') as f:
                    json.dump(progress, f, ensure_ascii=False, indent=2)
                
                # 从进度中移除该关键词
                has_changes = False
                if keyword in progress:
                    del progress[keyword]
                    has_changes = True
                    app.logger.info(f"从进度文件中移除关键词 '{keyword}'")
                else:
                    app.logger.info(f"进度文件中未找到关键词 '{keyword}'")
                
                # 只有在有变更时才写回文件
                if has_changes:
                    with open(progress_path, 'w', encoding='utf-8') as f:
                        json.dump(progress, f, ensure_ascii=False, indent=2)
                    updated_files.append("progress.json")
            except json.JSONDecodeError as e:
                error_msg = f"解析进度文件失败: {str(e)}"
                app.logger.error(error_msg)
                result["warnings"] = result.get("warnings", []) + [error_msg]
            except PermissionError as e:
                error_msg = f"进度文件权限错误: {str(e)}"
                app.logger.error(error_msg)
                result["warnings"] = result.get("warnings", []) + [error_msg]
            except Exception as e:
                error_msg = f"更新进度文件失败: {str(e)}"
                app.logger.error(error_msg)
                result["warnings"] = result.get("warnings", []) + [error_msg]
        else:
            app.logger.warning(f"进度文件不存在: {progress_path}")
        
        # 只有在数据库操作成功时才提交事务
        if len(result.get("warnings", [])) == 0 or not any("删除微博失败" in w for w in result.get("warnings", [])):
            conn.commit()
            app.logger.info(f"成功删除关键词 '{keyword}' 的所有相关数据")
        else:
            conn.rollback()
            app.logger.warning(f"由于存在警告，已回滚删除关键词 '{keyword}' 的操作")
            result["status"] = "partial_success"
            result["message"] = f"删除关键词 '{keyword}' 部分失败，请查看详细信息"
        
        # 添加详细的删除结果
        result["details"] = {
            "deleted_posts": deleted_posts,
            "deleted_comments": deleted_comments,
            "updated_files": updated_files
        }
        
        status_code = 200 if result["status"] == "success" else 207  # 使用207表示部分成功
        return jsonify(result), status_code
    
    except Exception as e:
        if conn:
            conn.rollback()
        error_msg = f"删除关键词失败: {str(e)}"
        app.logger.error(error_msg)
        return jsonify({"status": "error", "message": error_msg}), 500
    
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@app.route('/api/check_spider_alive', methods=['GET'])
@login_required
def check_spider_alive():
    """检查爬虫进程是否还活着，如果爬虫状态显示运行但实际进程不存在，则更新状态"""
    global spider_process
    
    # 使用静态变量来记录状态变化的计数，避免频繁切换
    if not hasattr(check_spider_alive, "inconsistency_count"):
        check_spider_alive.inconsistency_count = 0
        check_spider_alive.last_inconsistency_type = None
    
    status_path = os.path.join(os.path.dirname(__file__), 'spider_status.json')
    current_status = "unknown"
    
    # 读取当前状态
    if os.path.exists(status_path):
        try:
            with open(status_path, 'r', encoding='utf-8') as f:
                status_data = json.load(f)
                current_status = status_data.get("status", "unknown")
        except Exception as e:
            app.logger.error(f"读取爬虫状态失败: {str(e)}")
    
    # 检查爬虫进程
    process_alive = False
    if spider_process and spider_process.poll() is None:
        process_alive = True
    
    # 检查其他可能的爬虫进程
    other_scrapy_processes = []
    try:
        if os.name == 'nt':  # Windows
            find_cmd = 'wmic process where "name=\'python.exe\' and commandline like \'%scrapy%\'" get processid'
            result = subprocess.run(find_cmd, shell=True, capture_output=True, text=True)
            if result.returncode == 0:
                lines = result.stdout.strip().split('\n')
                for line in lines[1:]:  # 跳过标题行
                    pid = line.strip()
                    if pid.isdigit():
                        other_scrapy_processes.append(pid)
        else:  # Linux/Mac
            find_cmd = "pgrep -f 'scrapy crawl'"
            result = subprocess.run(find_cmd, shell=True, capture_output=True, text=True)
            if result.returncode == 0:
                other_scrapy_processes = result.stdout.strip().split('\n')
    except Exception as e:
        app.logger.error(f"查找其他爬虫进程失败: {str(e)}")
    
    # 如果有其他爬虫进程在运行，也视为爬虫活着
    if other_scrapy_processes:
        process_alive = True
    
    # 状态不一致时更新
    status_consistent = (
        (current_status in ["running", "started"] and process_alive) or
        (current_status in ["stopped", "completed", "unknown", "error"] and not process_alive)
    )
    
    if not status_consistent:
        # 确定当前不一致的类型
        current_inconsistency_type = None
        if current_status in ["running", "started"] and not process_alive:
            current_inconsistency_type = "shown_running_but_dead"
        elif current_status in ["stopped", "completed", "unknown", "error"] and process_alive:
            current_inconsistency_type = "shown_stopped_but_alive"
        
        # 判断是否与上次不一致类型相同
        if current_inconsistency_type == check_spider_alive.last_inconsistency_type:
            check_spider_alive.inconsistency_count += 1
        else:
            check_spider_alive.inconsistency_count = 1
            check_spider_alive.last_inconsistency_type = current_inconsistency_type
        
        # 只有当连续3次以上检测到同一类型的不一致才执行状态变更
        if check_spider_alive.inconsistency_count >= 3:
            try:
                # 如果状态显示运行，但进程已死，则更新为stopped
                if current_status in ["running", "started"] and not process_alive:
                    with open(status_path, 'w', encoding='utf-8') as f:
                        json.dump({"status": "stopped"}, f)
                    app.logger.warning("确认爬虫已停止：连续3次检测到爬虫进程不存在，已更新状态为stopped")
                    check_spider_alive.inconsistency_count = 0  # 重置计数
                
                # 如果状态显示已停止，但进程还在，则更新为running
                elif current_status in ["stopped", "completed", "unknown", "error"] and process_alive:
                    with open(status_path, 'w', encoding='utf-8') as f:
                        json.dump({"status": "running"}, f)
                    app.logger.warning("确认爬虫正在运行：连续3次检测到爬虫进程存在，已更新状态为running")
                    check_spider_alive.inconsistency_count = 0  # 重置计数
            except Exception as e:
                app.logger.error(f"更新爬虫状态失败: {str(e)}")
    else:
        # 状态一致时，重置计数
        check_spider_alive.inconsistency_count = 0
        check_spider_alive.last_inconsistency_type = None
    
    return jsonify({
        "status": current_status,
        "process_alive": process_alive,
        "consistent": status_consistent,
        "other_processes": len(other_scrapy_processes),
        "inconsistency_count": check_spider_alive.inconsistency_count
    })

# ------------------ 静态文件服务 ------------------
@app.route('/api/assets/<filename>')
def serve_asset(filename):
    assets_dir = os.path.join(os.path.dirname(__file__), 'fortend', 'weibo-dashboard', 'src', 'assets')
    return send_from_directory(assets_dir, filename)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)