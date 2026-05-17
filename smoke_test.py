#!/usr/bin/env python3
"""
冒烟测试脚本 - 验证 AI 自动回复完整流程

用法:
1. 配置 .env (填入 MINIMAX_API_KEY)
2. 配置 src/sightflow_agent/config/contacts.json (添加测试联系人)
3. 运行: python smoke_test.py --ocr "OCR识别的文本"

流程:
1. 加载配置
2. 防循环检查 (OCR hash)
3. 第一次 MiniMax 调用 (解析)
4. 第二次 MiniMax 调用 (回复)
5. 写入 SQLite 历史
6. 验证数据库记录
"""

import argparse
import logging
import os
import sys
import sqlite3
from pathlib import Path

# 添加 src 到路径
sys.path.insert(0, str(Path(__file__).parent / "src"))

from dotenv import load_dotenv

# 加载 .env
dotenv_path = Path(__file__).parent / ".env"
if dotenv_path.exists():
    load_dotenv(dotenv_path)
else:
    load_dotenv()  # 尝试系统环境变量

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger(__name__)


def check_env():
    """检查环境变量"""
    api_key = os.getenv("MINIMAX_API_KEY")
    if not api_key or api_key == "your-api-key-here":
        logger.error("MINIMAX_API_KEY 未配置!")
        logger.error("请编辑 .env 文件填入真实的 MiniMax API Key")
        sys.exit(1)
    logger.info(f"MINIMAX_API_KEY: {api_key[:8]}...")


def check_contacts_config():
    """检查 contacts.json 配置"""
    contacts_file = Path(__file__).parent / "src/sightflow_agent/config/contacts.json"
    if not contacts_file.exists():
        logger.error("contacts.json 不存在!")
        sys.exit(1)

    import json
    with open(contacts_file) as f:
        data = json.load(f)

    contacts = data.get("contacts", {})
    if not contacts:
        logger.error("contacts.json 中没有配置任何联系人!")
        logger.error("请添加测试联系人配置")
        sys.exit(1)

    logger.info(f"已配置联系人: {list(contacts.keys())}")
    return contacts


def load_test_contact(contacts):
    """加载测试联系人配置"""
    # 优先找 enabled=true 的联系人
    for name, cfg in contacts.items():
        if cfg.get("enabled"):
            logger.info(f"使用测试联系人: {name}, 角色: {cfg.get('role')}")
            return name
    return None


def run_smoke_test(ocr_text: str, contact_name: str):
    """运行冒烟测试"""
    from src.sightflow_agent.config_loader import merge_config, should_skip
    from src.sightflow_agent.storage.history_store import HistoryStore
    from src.sightflow_agent.ai_integration import MiniMaxClient
    from src.sightflow_agent.storage.history_store import ocr_fingerprint

    # 1. 加载配置
    logger.info("=" * 50)
    logger.info("步骤1: 加载配置")
    logger.info("=" * 50)
    config = merge_config(contact_name)
    if not config:
        logger.error(f"联系人 {contact_name} 未找到配置或未启用!")
        logger.error("请检查 contacts.json 配置")
        sys.exit(1)
    logger.info(f"配置加载成功: {config['name']}")
    logger.info(f"system_prompt: {config['system_prompt'][:50]}...")
    logger.info(f"delay: {config['min_delay']:.1f}s ~ {config['max_delay']:.1f}s")

    # 2. 防循环检查
    logger.info("=" * 50)
    logger.info("步骤2: 防循环检查 (OCR hash)")
    logger.info("=" * 50)
    db_path = os.getenv("HISTORY_DB", "data/chat_history.db")
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    store = HistoryStore(db_path)

    current_hash = ocr_fingerprint(ocr_text)
    last_hash = store.get_ocr_hash(contact_name)
    logger.info(f"当前 OCR hash: {current_hash}")
    logger.info(f"上次 OCR hash: {last_hash}")

    if should_skip(contact_name, ocr_text, store):
        logger.warning("OCR 未变，跳过 (防循环生效)")
        logger.info("可以修改 OCR 文本来重新测试")
        return

    logger.info("防循环检查通过，继续流程")

    # 3. 第一次 MiniMax 调用 (解析)
    logger.info("=" * 50)
    logger.info("步骤3: 第一次 MiniMax 调用 (解析)")
    logger.info("=" * 50)
    client = MiniMaxClient()
    parse_result = client._call(
        model=client.parse_model,
        messages=[{"role": "user", "content": f"提取最新一条对方消息，只返回内容：\n{ocr_text}"}],
        max_tokens=200
    )
    logger.info(f"解析结果: {parse_result}")

    # 4. 第二次 MiniMax 调用 (回复)
    logger.info("=" * 50)
    logger.info("步骤4: 第二次 MiniMax 调用 (回复)")
    logger.info("=" * 50)
    history = store.get_history(contact_name)
    logger.info(f"历史消息数: {len(history)}")

    reply = client._call(
        model=client.reply_model,
        messages=[
            {"role": "system", "content": config["system_prompt"]},
            *history,
            {"role": "user", "content": parse_result}
        ]
    )
    logger.info(f"AI 回复: {reply}")

    # 5. 写入 SQLite
    logger.info("=" * 50)
    logger.info("步骤5: 写入 SQLite 历史")
    logger.info("=" * 50)
    store.add_message(contact_name, "user", ocr_text)
    store.add_message(contact_name, "assistant", reply)
    logger.info("写入成功")

    # 6. 验证数据库
    logger.info("=" * 50)
    logger.info("步骤6: 验证数据库记录")
    logger.info("=" * 50)
    conn = sqlite3.connect(db_path)
    cur = conn.execute(
        "SELECT role, content FROM chat_history WHERE contact = ? ORDER BY timestamp ASC LIMIT 10",
        (contact_name,)
    )
    rows = cur.fetchall()
    conn.close()

    logger.info(f"chat_history 表记录数: {len(rows)}")
    for i, (role, content) in enumerate(rows):
        preview = content[:60] + ("..." if len(content) > 60 else "")
        logger.info(f"  [{i}] {role}: {preview}")

    # 验证 ocr_state 表
    conn = sqlite3.connect(db_path)
    cur = conn.execute("SELECT contact, hash FROM ocr_state")
    ocr_rows = cur.fetchall()
    conn.close()
    logger.info(f"ocr_state 表记录数: {len(ocr_rows)}")
    for contact, hash in ocr_rows:
        logger.info(f"  {contact}: {hash}")

    logger.info("=" * 50)
    logger.info("冒烟测试完成!")
    logger.info("=" * 50)


def main():
    parser = argparse.ArgumentParser(description="AI 自动回复冒烟测试")
    parser.add_argument("--ocr", required=True, help="OCR 识别的文本")
    parser.add_argument("--contact", help="测试联系人名称 (默认使用第一个 enabled=true 的)")
    args = parser.parse_args()

    logger.info("开始冒烟测试...")
    logger.info(f"OCR 文本: {args.ocr[:100]}...")

    # 检查环境
    check_env()
    contacts = check_contacts_config()
    contact_name = args.contact or load_test_contact(contacts)

    if not contact_name:
        logger.error("没有可用的测试联系人")
        sys.exit(1)

    run_smoke_test(args.ocr, contact_name)


if __name__ == "__main__":
    main()