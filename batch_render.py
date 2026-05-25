#!/usr/bin/env python3
"""
AI Card 主题批量渲染脚本

从 topics/ 读取主题配置，从 web/projects/<id>/content.json 加载内容，
依次执行：SVG 模板渲染 → SVG 质量检查 → PNG 高清渲染

用法：
  source .venv/bin/activate
  python3 batch_render.py                      # 渲染全部主题
  python3 batch_render.py --ids antifragile deep_work  # 仅渲染指定主题
  python3 batch_render.py --list               # 列出全部主题摘要
"""

import argparse
import sys
import time
from pathlib import Path

# 路径设置
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.template_engine import render_card_set, save_svg
from scripts.render_card import batch_render
from scripts.quality_check import batch_quality_check
from scripts.topic_loader import ALL_TOPICS, get_topic, list_topic_ids, topic_summary


def banner(text: str) -> None:
    """打印带框的标题行"""
    width = max(len(text) + 4, 50)
    print(f"\n{'━' * width}")
    print(f"  {text}")
    print(f"{'━' * width}")


def render_topic(topic_cfg: dict, output_root: Path) -> dict:
    """
    渲染单个主题的全套卡片。

    返回: {"id": str, "pages": int, "svg_ok": bool, "png_count": int, "errors": [str]}
    """
    tid = topic_cfg["id"]
    topic = topic_cfg["topic"]
    pages = topic_cfg["pages"]
    palette_id = topic_cfg.get("palette_id", "dark_amber")
    category_id = topic_cfg["category_id"]
    scenario_id = topic_cfg["scenario_id"]

    result = {
        "id": tid,
        "topic": topic,
        "pages": len(pages),
        "svg_ok": True,
        "png_count": 0,
        "errors": [],
    }

    project_dir = output_root / tid
    svg_dir = project_dir / "svg_output"
    exports_dir = project_dir / "exports"
    svg_dir.mkdir(parents=True, exist_ok=True)
    exports_dir.mkdir(parents=True, exist_ok=True)

    # ── SVG 渲染 ──
    try:
        svgs = render_card_set(
            topic=topic,
            category_id=category_id,
            scenario_id=scenario_id,
            pages=pages,
            palette_id=palette_id,
        )
        for i, svg in enumerate(svgs):
            save_svg(svg, svg_dir / f"page_{i + 1:02d}.svg")
        print(f"  [SVG] {tid}: {len(svgs)} 页 ✓")
    except Exception as e:
        msg = f"SVG 渲染失败: {e}"
        result["errors"].append(msg)
        result["svg_ok"] = False
        print(f"  [SVG] {tid}: ✗ {msg}")
        return result

    # ── 质量检查 ──
    try:
        reports = batch_quality_check(
            svg_dir=svg_dir,
            palette_id=palette_id,
            canvas="card_34",
        )
        for r in reports:
            status = r.overall.value.upper()
            if status == "FAIL":
                result["svg_ok"] = False
                for check in r.results:
                    if check.severity.value.upper() == "FAIL":
                        result["errors"].append(
                            f"质检 FAIL: {r.file} — {check.name}: {check.message}"
                        )
    except Exception as e:
        result["errors"].append(f"质检异常: {e}")

    # ── 物理阻断拦截 ──
    if not result["svg_ok"]:
        print(f"  [PNG] {tid}: ✗ 因质量检查 (FAIL) 物理阻断，跳过 PNG 渲染")
        return result

    # ── PNG 渲染 ──
    try:
        png_results = batch_render(
            svg_dir=svg_dir,
            output_dir=exports_dir,
            fmt="png",
            dpi=300,
        )
        result["png_count"] = len(png_results)
    except Exception as e:
        result["errors"].append(f"PNG 渲染失败: {e}")

    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="AI Card 主题批量渲染")
    parser.add_argument(
        "--ids", nargs="*", default=None,
        help="仅渲染指定主题 ID（空格分隔），留空则渲染全部",
    )
    parser.add_argument(
        "--list", action="store_true",
        help="列出全部主题摘要后退出",
    )
    parser.add_argument(
        "--output-dir", type=str, default=None,
        help="输出根目录（默认 web/projects/）",
    )
    args = parser.parse_args()

    # 列表模式
    if args.list:
        total = len(ALL_TOPICS)
        banner(f"AI Card 主题库（全部 {total} 个）")
        for i, s in enumerate(topic_summary(), 1):
            types_str = " → ".join(s["page_types"])
            print(f"  {i:02d}. [{s['id']}] {s['topic']} ({s['page_count']}页)  {types_str}")
        print(f"\n  共 {sum(s['page_count'] for s in topic_summary())} 页卡片")
        return

    # 确定渲染列表
    if args.ids:
        topics_to_render = []
        for tid in args.ids:
            t = get_topic(tid)
            if t:
                topics_to_render.append(t)
            else:
                print(f"  ⚠ 未知主题 ID: {tid}，跳过")
    else:
        topics_to_render = ALL_TOPICS

    total_topics = len(topics_to_render)
    total_pages = sum(len(t["pages"]) for t in topics_to_render)
    output_root = Path(args.output_dir) if args.output_dir else PROJECT_ROOT / "web" / "projects"

    banner(f"AI Card 批量渲染: {total_topics} 个主题, {total_pages} 页")
    print(f"  输出目录: {output_root}")

    t0 = time.time()
    results = []

    for idx, topic_cfg in enumerate(topics_to_render, 1):
        tid = topic_cfg["id"]
        topic_name = topic_cfg["topic"]
        page_count = len(topic_cfg["pages"])
        print(f"\n[{idx:02d}/{total_topics}] 「{topic_name}」（{page_count} 页）")

        result = render_topic(topic_cfg, output_root)
        results.append(result)

    # ── 汇总报告 ──
    elapsed = time.time() - t0
    banner("批量渲染结果汇总")

    ok_count = sum(1 for r in results if not r["errors"])
    warn_count = sum(1 for r in results if r["errors"] and r["svg_ok"])
    fail_count = sum(1 for r in results if not r["svg_ok"])
    total_png = sum(r["png_count"] for r in results)

    print(f"  主题总数:  {len(results)}")
    print(f"  成功:      {ok_count} ✓")
    if warn_count:
        print(f"  有警告:    {warn_count} ⚠")
    if fail_count:
        print(f"  失败:      {fail_count} ✗")
    print(f"  PNG 总数:  {total_png} 张")
    print(f"  总耗时:    {elapsed:.1f}s")

    # 详细错误报告
    errors = [(r["id"], r["topic"], r["errors"]) for r in results if r["errors"]]
    if errors:
        print(f"\n  ── 错误详情 ──")
        for tid, topic, errs in errors:
            for e in errs:
                print(f"    [{tid}] {e}")

    print()

    # 按主题列表
    print(f"  ── 逐主题结果 ──")
    for r in results:
        icon = "✓" if not r["errors"] else ("⚠" if r["svg_ok"] else "✗")
        print(f"    {icon} {r['id']:30s}  {r['pages']}页 → {r['png_count']} PNG")
    print()


if __name__ == "__main__":
    main()
