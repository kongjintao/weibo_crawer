# utils/cookie_tool.py
import json
import os

def input_cookies():
    # 获取配置文件路径（同目录下）
    config_path = os.path.join(os.path.dirname(__file__), "cookie_config.json")

    # 检查配置文件是否存在
    if not os.path.exists(config_path):
        raise FileNotFoundError("未找到 cookie_config.json 文件，请创建并填写 SUB 和 SUBP 值")

    # 读取并解析 JSON 文件
    with open(config_path, "r", encoding="utf-8") as f:
        data = json.load(f)
        sub = data.get("SUB")
        subp = data.get("SUBP")

        # 检查字段是否完整
        if not sub or not subp:
            raise ValueError("cookie_config.json 中缺少 SUB 或 SUBP 值")

        return {"SUB": sub, "SUBP": subp}
