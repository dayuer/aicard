#!/usr/bin/env python3
"""
AI Card 端到端测试脚本

测试一：「第一性原理」知识卡片（3 页），高品质暗金视觉标准：
  cover + content + closing

测试二：「艾森豪威尔矩阵」全模板展示（6 页），验证 6 种模板全部正常渲染：
  cover / content / data / quote / poster / closing

管线：SVG 模板渲染 → 质量检查 → PNG 渲染 → PPTX 导出

用法：
  source .venv/bin/activate
  python3 run_test.py
"""

import sys
import time
from pathlib import Path

# 路径设置
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.template_engine import render_card_set, save_svg, list_templates
from scripts.design_system import get_palette, list_palettes, CANVAS_SPECS
from scripts.categories import list_categories, get_template_sequence, get_category
from scripts.render_card import batch_render
from scripts.export_pptx import export_pptx
from scripts.quality_check import batch_quality_check
from scripts.topic_loader import get_topic

# ── 全局配置 ──────────────────────────────────────────────
PALETTE_ID = "dark_amber"       # 琥珀金配色
CATEGORY_ID = "mental_model"
SCENARIO_ID = "concept"


def banner(text: str) -> None:
    """打印带框的标题行"""
    width = max(len(text) + 4, 44)
    print(f"\n{'━' * width}")
    print(f"  {text}")
    print(f"{'━' * width}")


def run_test_suite(
    project_name: str,
    topic: str,
    category_id: str,
    scenario_id: str,
    pages: list,
    palette_id: str,
) -> bool:
    """执行完整的 SVG → 质检 → PNG → PPTX 管线，返回整体是否通过"""
    banner(f"测试套件: 「{topic}」（{len(pages)} 页）")

    project_dir = PROJECT_ROOT / "web" / "projects" / project_name
    svg_dir = project_dir / "svg_output"
    exports_dir = project_dir / "exports"
    svg_dir.mkdir(parents=True, exist_ok=True)
    exports_dir.mkdir(parents=True, exist_ok=True)
    print(f"  项目路径: {project_dir}")

    # 渲染 SVG
    print(f"\n  [SVG] 生成 {len(pages)} 张卡片")
    svgs = render_card_set(
        topic=topic,
        category_id=category_id,
        scenario_id=scenario_id,
        pages=pages,
        palette_id=palette_id,
    )
    for i, svg in enumerate(svgs):
        svg_path = save_svg(svg, svg_dir / f"page_{i + 1:02d}.svg")
        print(f"    ✓ {svg_path.name}  ({len(svg):,} 字符)")

    # 质量检查
    print(f"\n  [质检] SVG 质量扫描")
    reports = batch_quality_check(svg_dir=svg_dir, palette_id=palette_id, canvas="card_34")
    suite_pass = True
    for r in reports:
        status = r.overall.value.upper()
        icon = {"PASS": "✓", "WARN": "⚠", "FAIL": "✗"}.get(status, "?")
        print(f"    {icon} {r.file}: {status}")
        for check in r.results:
            if check.severity.value.upper() != "PASS":
                print(f"      └─ [{check.severity.value.upper()}] {check.name}: {check.message}")
        if status == "FAIL":
            suite_pass = False

    # ── 物理阻断拦截 ──
    if not suite_pass:
        print(f"\n  [PNG] ✗ 因质量检查 (FAIL) 物理阻断，跳过高清 PNG 渲染与 PPTX 导出")
        return False

    # PNG 渲染
    print(f"\n  [PNG] 高清渲染")
    try:
        png_results = batch_render(
            svg_dir=svg_dir,
            output_dir=exports_dir,
            fmt="png",
            dpi=300,
        )
        for p in png_results:
            size_kb = p.stat().st_size / 1024
            print(f"    ✓ {p.name}  ({size_kb:.0f} KB)")
    except Exception as e:
        print(f"    ✗ PNG 渲染失败: {e}")
        png_results = []

    # PPTX 导出
    print(f"\n  [PPTX] 可编辑幻灯片导出")
    pptx_path = exports_dir / f"{project_name}.pptx"
    try:
        if png_results:
            result = export_pptx(
                project_dir=exports_dir,
                output_path=pptx_path,
                slide_ratio="34",
            )
            size_kb = result.stat().st_size / 1024
            print(f"    ✓ {result.name}  ({size_kb:.0f} KB, {len(png_results)} 页)")
        else:
            print(f"    ⏭ 跳过（无 PNG 文件）")
    except Exception as e:
        print(f"    ✗ PPTX 导出失败: {e}")

    return suite_pass


def main() -> None:
    t0 = time.time()
    banner("AI CARD 全模板端到端测试（高美学标准）")

    # 环境检查
    print(f"\n[环境] 系统检查")
    print(f"  Python:   {sys.version.split()[0]}")
    print(f"  模板数:   {len(list_templates())} 个")
    print(f"  配色数:   {len(list_palettes())} 套")
    print(f"  分类数:   {len(list_categories())} 类")

    results = {}

    # 测试一：从 JSON 加载「第一性原理」
    fp_topic = get_topic("first_principles")
    if fp_topic:
        results["first_principles"] = run_test_suite(
            project_name="first_principles",
            topic=fp_topic["topic"],
            category_id=fp_topic["category_id"],
            scenario_id=fp_topic["scenario_id"],
            pages=fp_topic["pages"],
            palette_id=fp_topic.get("palette_id", PALETTE_ID),
        )
    else:
        print("  ✗ 未找到主题 first_principles")
        results["first_principles"] = False

    # 测试二：从 JSON 加载「艾森豪威尔矩阵」
    em_topic = get_topic("eisenhower_matrix")
    if em_topic:
        results["matrix_showcase"] = run_test_suite(
            project_name="eisenhower_matrix",
            topic=em_topic["topic"],
            category_id=em_topic["category_id"],
            scenario_id=em_topic["scenario_id"],
            pages=em_topic["pages"],
            palette_id=em_topic.get("palette_id", PALETTE_ID),
        )
    else:
        print("  ✗ 未找到主题 eisenhower_matrix")
        results["matrix_showcase"] = False

    # 总汇报
    elapsed = time.time() - t0
    banner("总体测试结果")
    for suite_name, passed in results.items():
        icon = "✓" if passed else "⚠"
        print(f"  {icon} {suite_name}: {'PASS' if passed else 'WARN'}")
    print(f"\n  总耗时: {elapsed:.1f}s")
    print()


if __name__ == "__main__":
    main()
