"""
AI Card 主题加载器 — 统一导出接口

从 topics/ 读取主题元数据（JSON 配置），从 web/projects/<id>/content.json 加载页面内容，
合并后对外暴露 ALL_TOPICS 列表和按 id 检索的 get_topic() 函数。
"""

import json
from pathlib import Path

# ── 路径常量 ──
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_TOPICS_DIR = _PROJECT_ROOT / "topics"
_PROJECTS_DIR = _PROJECT_ROOT / "web" / "projects"


def _load_all_topics() -> list[dict]:
    """
    扫描 topics/ 目录加载全部主题配置，并合并对应的 content.json 页面数据。

    返回的每个 dict 结构：
      id, topic, topic_en, category_id, scenario_id, palette_id, pages
    """
    topics: list[dict] = []

    if not _TOPICS_DIR.exists():
        return topics

    for config_path in sorted(_TOPICS_DIR.glob("*.json")):
        with config_path.open("r", encoding="utf-8") as f:
            config = json.load(f)

        tid = config.get("id", config_path.stem)

        # 加载项目内容文件
        content_path = _PROJECTS_DIR / tid / "content.json"
        if content_path.exists():
            with content_path.open("r", encoding="utf-8") as f:
                content = json.load(f)
            config["pages"] = content.get("pages", [])
        else:
            config["pages"] = []

        topics.append(config)

    return topics


# ── 全量数据 ──
ALL_TOPICS: list[dict] = _load_all_topics()

# 按 id 索引，O(1) 查找
_TOPIC_INDEX: dict[str, dict] = {t["id"]: t for t in ALL_TOPICS}


def get_topic(topic_id: str) -> dict | None:
    """按 id 获取单个主题配置（含 pages）"""
    return _TOPIC_INDEX.get(topic_id)


def list_topic_ids() -> list[str]:
    """返回全部主题 id 列表（按文件名排序）"""
    return [t["id"] for t in ALL_TOPICS]


def topic_summary() -> list[dict]:
    """每个主题的摘要信息（供 CLI 展示）"""
    return [
        {
            "id": t["id"],
            "topic": t["topic"],
            "topic_en": t["topic_en"],
            "category_id": t["category_id"],
            "page_count": len(t["pages"]),
            "page_types": [p["type"] for p in t["pages"]],
        }
        for t in ALL_TOPICS
    ]
