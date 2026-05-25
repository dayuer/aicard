"""
AI Card PPTX 导出器

职责：将一组渲染好的 PNG 卡片图导出为 PPTX 演示文稿。
混合策略 — 每页幻灯片 = PNG 全屏背景 + native 文本框覆盖层（文字可搜索可编辑）。

CLI 入口：
    python3 -m scripts.export_pptx <project_dir> [--output exports/output.pptx]
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import click
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from rich.console import Console

console = Console()

# ── 幻灯片尺寸预设 ───────────────────────────────────────
# PPTX 内部单位: EMU（English Metric Units, 914400 EMU = 1 inch）

@dataclass(frozen=True)
class SlideSize:
    """幻灯片尺寸规格"""
    id: str
    label: str
    width_emu: int
    height_emu: int


SLIDE_SIZES: dict[str, SlideSize] = {
    "34": SlideSize(
        id="34", label="3:4 竖版",
        width_emu=Emu(6858000),   # 7.5 inch (近似 3:4)
        height_emu=Emu(9144000),  # 10 inch
    ),
    "169": SlideSize(
        id="169", label="16:9 横版",
        width_emu=Emu(12192000),  # 13.333 inch
        height_emu=Emu(6858000),  # 7.5 inch
    ),
}


def _hex_to_rgb_color(hex_color: str) -> RGBColor:
    """#rrggbb → pptx RGBColor"""
    h = hex_color.lstrip("#")
    return RGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def _detect_slide_ratio(project_dir: Path) -> str:
    """
    自动检测幻灯片比例。
    从 project 元数据或 PNG 文件尺寸推断。
    """
    # 尝试读取项目元数据
    meta_path = project_dir / "meta.json"
    if meta_path.exists():
        with meta_path.open("r", encoding="utf-8") as f:
            meta = json.load(f)
        canvas = meta.get("canvas", "card_34")
        return "169" if "169" in canvas else "34"

    # 尝试从 PNG 尺寸推断
    png_files = sorted(project_dir.glob("*.png"))
    if png_files:
        from PIL import Image
        with Image.open(png_files[0]) as img:
            w, h = img.size
            ratio = w / h
            return "169" if ratio > 1.2 else "34"

    return "34"


def _load_text_overlays(project_dir: Path) -> list[dict[str, Any]]:
    """
    加载文本覆盖层数据。
    从 project_dir/text_overlays.json 读取，或返回空列表。
    格式: [{"page": 1, "texts": [{"content": "...", "x": 0.1, "y": 0.1, "size": 24, "color": "#fff"}]}]
    """
    overlay_path = project_dir / "text_overlays.json"
    if not overlay_path.exists():
        return []
    with overlay_path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _add_text_box(
    slide: Any,
    text: str,
    left_ratio: float,
    top_ratio: float,
    width_ratio: float,
    height_ratio: float,
    slide_width: int,
    slide_height: int,
    font_size: int = 18,
    font_color: str = "#ffffff",
    bold: bool = False,
    alignment: PP_ALIGN = PP_ALIGN.LEFT,
) -> None:
    """在幻灯片上添加文本框（位置用比例指定）"""
    left = int(slide_width * left_ratio)
    top = int(slide_height * top_ratio)
    width = int(slide_width * width_ratio)
    height = int(slide_height * height_ratio)

    txbox = slide.shapes.add_textbox(left, top, width, height)
    tf = txbox.text_frame
    tf.word_wrap = True

    p = tf.paragraphs[0]
    p.text = text
    p.alignment = alignment
    p.font.size = Pt(font_size)
    p.font.color.rgb = _hex_to_rgb_color(font_color)
    p.font.bold = bold


def export_pptx(
    project_dir: Path,
    output_path: Path,
    slide_ratio: str | None = None,
) -> Path:
    """
    将项目目录中的 PNG 卡片导出为 PPTX。

    参数:
        project_dir:  包含 PNG 和可选 text_overlays.json 的目录
        output_path:  输出 PPTX 路径
        slide_ratio:  幻灯片比例 ("34" | "169")，None 则自动检测

    返回:
        输出文件路径
    """
    # 查找 PNG 文件
    png_files = sorted(project_dir.glob("*.png"))
    if not png_files:
        raise FileNotFoundError(f"目录 {project_dir} 下未找到 PNG 文件")

    # 确定幻灯片尺寸
    ratio = slide_ratio or _detect_slide_ratio(project_dir)
    size = SLIDE_SIZES.get(ratio, SLIDE_SIZES["34"])

    # 加载文本覆盖层
    overlays = _load_text_overlays(project_dir)
    overlay_map: dict[int, list[dict]] = {}
    for entry in overlays:
        page = entry.get("page", 0)
        overlay_map[page] = entry.get("texts", [])

    # 创建 PPTX
    prs = Presentation()
    prs.slide_width = size.width_emu
    prs.slide_height = size.height_emu

    # 使用空白布局
    blank_layout = prs.slide_layouts[6]

    for i, png_path in enumerate(png_files):
        slide = prs.slides.add_slide(blank_layout)

        # 添加全屏背景图
        slide.shapes.add_picture(
            str(png_path),
            left=0, top=0,
            width=size.width_emu,
            height=size.height_emu,
        )

        # 叠加 native 文本框（如有）
        page_texts = overlay_map.get(i + 1, [])
        for txt_cfg in page_texts:
            _add_text_box(
                slide,
                text=txt_cfg.get("content", ""),
                left_ratio=txt_cfg.get("x", 0.05),
                top_ratio=txt_cfg.get("y", 0.05),
                width_ratio=txt_cfg.get("w", 0.9),
                height_ratio=txt_cfg.get("h", 0.1),
                slide_width=size.width_emu,
                slide_height=size.height_emu,
                font_size=txt_cfg.get("size", 18),
                font_color=txt_cfg.get("color", "#ffffff"),
                bold=txt_cfg.get("bold", False),
            )

    # 保存
    output_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(output_path))
    return output_path


# ═══════════════════════════════════════════════════════════
# CLI 入口
# ═══════════════════════════════════════════════════════════

@click.command()
@click.argument("project_dir", type=click.Path(exists=True))
@click.option("--output", type=click.Path(), default=None,
              help="输出 PPTX 路径（默认 <project_dir>/exports/output.pptx）")
@click.option("--ratio", type=click.Choice(["34", "169"]), default=None,
              help="幻灯片比例（默认自动检测）")
def main(project_dir: str, output: str | None, ratio: str | None) -> None:
    """PPTX 导出器

    PROJECT_DIR 是包含渲染好的 PNG 卡片的目录。
    """
    proj_dir = Path(project_dir)

    # 确定输出路径
    if output:
        out_path = Path(output)
    else:
        out_path = proj_dir / "exports" / "output.pptx"

    console.print(f"\n[bold cyan]AI Card PPTX 导出器[/bold cyan]")
    console.print(f"  项目: {proj_dir}")
    console.print(f"  输出: {out_path}")
    if ratio:
        console.print(f"  比例: {SLIDE_SIZES[ratio].label}")
    console.print()

    try:
        result = export_pptx(proj_dir, out_path, slide_ratio=ratio)
        size_kb = result.stat().st_size / 1024
        png_count = len(list(proj_dir.glob("*.png")))
        console.print(f"[bold green]✓ 导出成功[/bold green]")
        console.print(f"  幻灯片: {png_count} 页")
        console.print(f"  文件: {result}")
        console.print(f"  大小: {size_kb:.1f} KB\n")
    except FileNotFoundError as e:
        console.print(f"[red]✗ {e}[/red]")
        sys.exit(1)
    except Exception as e:
        console.print(f"[red]✗ 导出失败: {e}[/red]")
        sys.exit(1)


if __name__ == "__main__":
    main()
