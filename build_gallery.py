#!/usr/bin/env python3
"""
AI Card 作品馆数据生成器

扫描 web/projects/ 目录，为每个主题收集元数据和 PNG 路径，
输出 web/gallery_data.json 供静态页面加载。
"""

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.topic_loader import ALL_TOPICS
from scripts.categories import CATEGORIES


def build_gallery_data() -> list[dict]:
    """扫描所有主题项目目录，生成画廊数据"""
    projects_dir = PROJECT_ROOT / "web" / "projects"
    results = []

    for topic in ALL_TOPICS:
        tid = topic["id"]
        project_dir = projects_dir / tid
        exports_dir = project_dir / "exports"

        if not exports_dir.exists():
            continue

        # 收集 PNG 文件
        pngs = sorted(exports_dir.glob("page_*.png"))
        if not pngs:
            continue

        # 分类信息
        cat = CATEGORIES.get(topic.get("category_id", ""))
        cat_label = cat.label if cat else topic.get("category_id", "")
        cat_icon = cat.icon if cat else ""

        # 场景信息
        scenario_id = topic.get("scenario_id", "")
        scenario_label = ""
        if cat:
            for s in cat.scenarios:
                if s.id == scenario_id:
                    scenario_label = s.label
                    break

        # 配色信息
        palette_id = topic.get("palette_id", "dark_amber")

        work = {
            "id": tid,
            "title": topic["topic"],
            "title_en": topic["topic_en"],
            "category_id": topic.get("category_id", ""),
            "category_label": cat_label,
            "category_icon": cat_icon,
            "scenario_label": scenario_label,
            "palette_id": palette_id,
            "page_count": len(pngs),
            # 相对路径（相对于 web/ 目录）
            "cover_png": f"projects/{tid}/exports/{pngs[0].name}",
            "pages": [
                {
                    "png_url": f"projects/{tid}/exports/{p.name}",
                    "index": i + 1,
                }
                for i, p in enumerate(pngs)
            ],
        }
        results.append(work)

    return results


def main():
    data = build_gallery_data()
    output_path = PROJECT_ROOT / "web" / "gallery_data.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with output_path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"✓ 已生成 {len(data)} 组作品数据 → {output_path}")
    total_pages = sum(w["page_count"] for w in data)
    print(f"  总页数: {total_pages}")
    palettes = set(w["palette_id"] for w in data)
    print(f"  配色方案: {len(palettes)} 套")


if __name__ == "__main__":
    main()
