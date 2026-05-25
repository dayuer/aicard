#!/usr/bin/env python3
"""
AI Card 审计工具集

包含文本溢出审计和渲染对齐检查工具，用于批量巡检所有主题的排版合规性。

用法：
  source .venv/bin/activate
  python3 -m scripts.audit_tools overflow    # 文本溢出审计
  python3 -m scripts.audit_tools align <png路径>  # 对齐检查
"""

import re
import sys
from pathlib import Path

# ── 高亮标记清理 ──
_HL_PATTERN = re.compile(r'\[\[(.*?)\]\]')


def clean_text(text: str) -> str:
    """去除高亮标记 [[...]]，返回纯文本"""
    return _HL_PATTERN.sub(r'\1', text) if text else ""


# ═══════════════════════════════════════════════════════════
# 文本溢出审计
# ═══════════════════════════════════════════════════════════

# 每种页面类型的单行字数阈值
_OVERFLOW_THRESHOLDS = {
    "closing": 12,    # 字号 74px：12字 × 74 = 888px + 72x = 960px
    "poster": 10,     # 字号 90px：10字 × 90 = 900px + 72x = 972px
    "quote": 12,      # 字号 74px：12字 × 74 = 888px + 72x = 960px
    "content": 12,    # heading 字号 74px：12字 × 74 = 888px
}

# 每种页面类型对应的文本行字段
_TEXT_FIELDS = {
    "closing": "closing_lines",
    "poster": "headline_lines",
    "quote": "quote_lines",
    "content": "heading_lines",
}


def audit_text_overflow(topics: list[dict]) -> int:
    """
    审计所有主题的文本行宽度，检测潜在溢出。

    参数：topics 列表，每项含 id, topic, pages
    返回：发现的溢出问题数量
    """
    print("=" * 60)
    print("  AI Card 全主题文本行宽度与溢出审计")
    print("=" * 60)

    issues = 0

    for topic in topics:
        tid = topic["id"]
        topic_name = topic["topic"]

        for p_idx, page in enumerate(topic["pages"], 1):
            ptype = page["type"]
            if ptype not in _OVERFLOW_THRESHOLDS:
                continue

            field = _TEXT_FIELDS[ptype]
            lines = page.get(field, [])
            limit = _OVERFLOW_THRESHOLDS[ptype]

            for l_idx, line in enumerate(lines, 1):
                pure = clean_text(line)
                if len(pure) > limit:
                    print(
                        f"[🚨 OVERFLOW] 主题: {topic_name} ({tid}) "
                        f"| 页码: {p_idx:02d} ({ptype})"
                    )
                    print(f"  第 {l_idx} 行字数 {len(pure)} (上限 {limit}): \"{pure}\"")
                    issues += 1

    print("=" * 60)
    if issues > 0:
        print(f"  审计完成！共发现 {issues} 处潜在字数超标/溢出隐患。")
    else:
        print("  🎉 审计完成！所有主题及页面未发现任何字数超限问题！")
    print("=" * 60)

    return issues


# ═══════════════════════════════════════════════════════════
# 渲染对齐检查
# ═══════════════════════════════════════════════════════════

def check_alignment(image_path: str) -> None:
    """
    分析渲染后的 PNG 图片中文字对齐情况。

    基于像素颜色差异检测文字区域，计算留白分布和居中偏移。
    依赖 Pillow (PIL)。
    """
    try:
        from PIL import Image
    except ImportError:
        print("✗ 对齐检查需要 Pillow 库：pip install Pillow")
        return

    img = Image.open(image_path)
    w, h = img.size
    print(f"图片尺寸: {w}x{h}")

    # SVG 画布基准为 1080x1440
    scale_x = w / 1080.0
    scale_y = h / 1440.0
    print(f"缩放比例: scale_x={scale_x:.2f}, scale_y={scale_y:.2f}")

    img_rgb = img.convert("RGB")

    # 分类标签框大致范围 (SVG 逻辑坐标)
    box_x1 = int(72 * scale_x)
    box_y1 = int(80 * scale_y)
    box_x2 = int(180 * scale_x)
    box_y2 = int(124 * scale_y)

    # 排除边框像素，只看内部
    inner_x1 = box_x1 + int(4 * scale_x)
    inner_x2 = box_x2 - int(4 * scale_x)
    inner_y1 = box_y1 + int(4 * scale_y)
    inner_y2 = box_y2 - int(4 * scale_y)

    # 参考背景色
    bg_color = img_rgb.getpixel((int(50 * scale_x), int(50 * scale_y)))
    print(f"参考背景色: {bg_color}")

    # 找文字像素
    text_pixels = []
    for y in range(inner_y1, inner_y2 + 1):
        for x in range(inner_x1, inner_x2 + 1):
            r, g, b = img_rgb.getpixel((x, y))
            if (abs(r - bg_color[0]) > 40
                    or abs(g - bg_color[1]) > 40
                    or abs(b - bg_color[2]) > 40):
                text_pixels.append((x, y))

    if not text_pixels:
        print("未检测到文字像素！")
        return

    xs = [p[0] for p in text_pixels]
    ys = [p[1] for p in text_pixels]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)

    # 转换为逻辑坐标
    log_min_x = min_x / scale_x
    log_max_x = max_x / scale_x
    log_min_y = min_y / scale_y
    log_max_y = max_y / scale_y

    print(f"文字逻辑包围盒: x=[{log_min_x:.2f}, {log_max_x:.2f}], "
          f"y=[{log_min_y:.2f}, {log_max_y:.2f}]")

    pad_left = log_min_x - 72
    pad_right = 180 - log_max_x
    pad_top = log_min_y - 80
    pad_bottom = 124 - log_max_y

    print(f"--- 留白分析 ---")
    print(f"左留白: {pad_left:.2f} px")
    print(f"右留白: {pad_right:.2f} px")
    print(f"左右差值 (左 - 右): {pad_left - pad_right:.2f} px")
    print(f"上留白: {pad_top:.2f} px")
    print(f"下留白: {pad_bottom:.2f} px")
    print(f"上下差值 (上 - 下): {pad_top - pad_bottom:.2f} px")


# ═══════════════════════════════════════════════════════════
# CLI 入口
# ═══════════════════════════════════════════════════════════

def main():
    if len(sys.argv) < 2:
        print("用法:")
        print("  python3 -m scripts.audit_tools overflow    # 文本溢出审计")
        print("  python3 -m scripts.audit_tools align <png>  # 对齐检查")
        sys.exit(1)

    cmd = sys.argv[1]

    if cmd == "overflow":
        # 加载全部主题数据
        project_root = Path(__file__).resolve().parent.parent
        sys.path.insert(0, str(project_root))
        from scripts.topic_loader import ALL_TOPICS
        issues = audit_text_overflow(ALL_TOPICS)
        sys.exit(1 if issues > 0 else 0)

    elif cmd == "align":
        if len(sys.argv) < 3:
            print("请指定 PNG 文件路径")
            sys.exit(1)
        check_alignment(sys.argv[2])

    else:
        print(f"未知命令: {cmd}")
        sys.exit(1)


if __name__ == "__main__":
    main()
