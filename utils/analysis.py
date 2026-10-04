import pymysql
import pandas as pd
import matplotlib.pyplot as plt
import os
import matplotlib
matplotlib.use('Agg')
plt.rcParams['font.sans-serif'] = ['SimHei']  # 中文字体
plt.rcParams['axes.unicode_minus'] = False    # 正常显示负号

def get_hotness_data():
    # 连接数据库
    conn = pymysql.connect(host='localhost', user='root', password='123456', db='weibo_data', charset='utf8mb4')
    df = pd.read_sql("SELECT keyword, reposts, comments, likes FROM posts", conn)
    conn.close()

    # 确保转成数值类型
    df['reposts'] = pd.to_numeric(df['reposts'], errors='coerce').fillna(0)
    df['comments'] = pd.to_numeric(df['comments'], errors='coerce').fillna(0)
    df['likes'] = pd.to_numeric(df['likes'], errors='coerce').fillna(0)

    print(f"总共抓取到微博数量：{len(df)}")

    if df.empty:
        print("没有有效的数据！")
        return {}

    # 计算每条微博热度
    df['hotness'] = df['reposts'] * 0.3 + df['comments'] * 0.5 + df['likes'] * 0.2

    # 按关键词分组累加热度
    hotness_by_keyword = df.groupby('keyword')['hotness'].sum()

    return hotness_by_keyword.to_dict()


def draw_hotness_bar(hotness_dict):
    if not hotness_dict:
        print("没有热度数据，无法画图！")
        return

    #获取当前文件所在目录路径
    current_dir = os.path.dirname(os.path.abspath(__file__))

    # 定义前端项目的 assets 目录路径
    assets_dir = os.path.join(current_dir, '..', 'fortend', 'weibo-dashboard', 'src', 'assets')

    # --- 下面是原来画图的逻辑 ---
    sorted_items = sorted(hotness_dict.items(), key=lambda x: x[1], reverse=True)
    keywords = [item[0] for item in sorted_items]
    hotness_values = [item[1] for item in sorted_items]

    plt.figure(figsize=(10, 6))
    bars = plt.bar(keywords, hotness_values, color='skyblue')

    plt.title("不同关键词微博热度总和对比")
    plt.xlabel("关键词")
    plt.ylabel("热度总和")
    plt.xticks(rotation=45)

    # 给每根柱子顶部加数字
    for bar, value in zip(bars, hotness_values):
        plt.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 10, f"{value:.1f}", ha='center', va='bottom',
                 fontsize=8)

    plt.tight_layout()

    # 保存图片
    hotness_image_path = os.path.join(assets_dir, 'hotness.png')
    plt.savefig(hotness_image_path)

    plt.close()

    print("✅ 关键词热度柱状图已保存到 assets/hotness.png")
def get_post_count_per_keyword():#计算每个关键词的文章数
    # 连接数据库
    conn = pymysql.connect(host='localhost', user='root', password='123456', db='weibo_data', charset='utf8mb4')
    df = pd.read_sql("SELECT keyword FROM posts", conn)
    conn.close()

    if df.empty:
        return {}

    # 按关键词统计数量
    post_count = df['keyword'].value_counts().to_dict()
    return post_count


# ----------------- 主函数入口 -----------------
if __name__ == '__main__':
    results = get_hotness_data()

    if results:
        print("\n📢 各关键词的总热度：")
        for keyword, total_hotness in sorted(results.items(), key=lambda x: x[1], reverse=True):
            print(f"关键词: {keyword} ➔ 热度总和: {total_hotness:.2f}")

        # 绘制柱状图
        draw_hotness_bar(results)
    else:
        print("没有任何热度数据可输出！")
