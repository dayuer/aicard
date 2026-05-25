"""
AI Card SVG → PNG/JPG 渲染器

职责：使用 CairoSVG 将 SVG 转为 PNG（默认 300dpi），
可选通过 Pillow 转为 JPG。支持单文件和批量目录渲染。

CLI 入口：
    python3 -m scripts.render_card <svg_dir> [--format png|jpg] [--quality 95] [--output-dir ./exports]
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Literal

import click
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
from rich.table import Table

console = Console()

# ── 默认参数 ──────────────────────────────────────────────
DEFAULT_DPI = 300
DEFAULT_QUALITY = 95
SUPPORTED_FORMATS = ("png", "jpg")

# SVG 基础分辨率假设: 96 dpi → 缩放倍率 = target_dpi / 96
_BASE_DPI = 96


def _compute_scale(dpi: int) -> float:
    """计算 CairoSVG 的缩放系数"""
    return dpi / _BASE_DPI


def render_svg_to_png(
    svg_path: Path,
    output_path: Path,
    dpi: int = DEFAULT_DPI,
) -> Path:
    """
    单个 SVG → PNG 渲染。

    参数:
        svg_path:    输入 SVG 文件路径
        output_path: 输出 PNG 文件路径
        dpi:         渲染分辨率
    """
    import cairosvg

    output_path.parent.mkdir(parents=True, exist_ok=True)
    scale = _compute_scale(dpi)

    cairosvg.svg2png(
        url=str(svg_path),
        write_to=str(output_path),
        scale=scale,
    )
    return output_path


def convert_png_to_jpg(
    png_path: Path,
    jpg_path: Path,
    quality: int = DEFAULT_QUALITY,
) -> Path:
    """PNG → JPG 转换（通过 Pillow）"""
    from PIL import Image

    jpg_path.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(png_path) as img:
        # 移除 alpha 通道（JPG 不支持透明）
        if img.mode in ("RGBA", "LA", "P"):
            bg = Image.new("RGB", img.size, (255, 255, 255))
            bg.paste(img, mask=img.split()[-1] if img.mode == "RGBA" else None)
            img = bg
        elif img.mode != "RGB":
            img = img.convert("RGB")
        img.save(jpg_path, "JPEG", quality=quality, optimize=True)
    return jpg_path


def render_svg_to_image(
    svg_path: Path,
    output_dir: Path,
    fmt: Literal["png", "jpg"] = "png",
    dpi: int = DEFAULT_DPI,
    quality: int = DEFAULT_QUALITY,
) -> Path:
    """
    SVG → 图片（PNG 或 JPG）。

    JPG 模式会先生成 PNG 中间文件再转换，中间文件保留。
    """
    stem = svg_path.stem
    png_path = output_dir / f"{stem}.png"

    # 第一步：SVG → PNG
    render_svg_to_png(svg_path, png_path, dpi=dpi)

    if fmt == "jpg":
        jpg_path = output_dir / f"{stem}.jpg"
        convert_png_to_jpg(png_path, jpg_path, quality=quality)
        return jpg_path

    return png_path


def batch_render(
    svg_dir: Path,
    output_dir: Path,
    fmt: Literal["png", "jpg"] = "png",
    dpi: int = DEFAULT_DPI,
    quality: int = DEFAULT_QUALITY,
) -> list[Path]:
    """
    批量渲染目录下所有 SVG 文件。

    返回生成的图片路径列表。
    """
    svg_files = sorted(svg_dir.glob("*.svg"))
    if not svg_files:
        console.print(f"[yellow]⚠ 目录 {svg_dir} 下未找到 SVG 文件[/yellow]")
        return []

    output_dir.mkdir(parents=True, exist_ok=True)
    results: list[Path] = []

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        console=console,
    ) as progress:
        task = progress.add_task("渲染中...", total=len(svg_files))

        for svg_path in svg_files:
            progress.update(task, description=f"渲染 {svg_path.name}")
            output = render_svg_to_image(
                svg_path, output_dir, fmt=fmt, dpi=dpi, quality=quality,
            )
            results.append(output)
            progress.advance(task)

    return results


# ═══════════════════════════════════════════════════════════
# CLI 入口
# ═══════════════════════════════════════════════════════════

@click.command()
@click.argument("svg_source", type=click.Path(exists=True))
@click.option("--format", "fmt", type=click.Choice(SUPPORTED_FORMATS), default="png",
              help="输出格式（默认 png）")
@click.option("--dpi", type=int, default=DEFAULT_DPI,
              help=f"渲染分辨率（默认 {DEFAULT_DPI}）")
@click.option("--quality", type=int, default=DEFAULT_QUALITY,
              help=f"JPG 质量（默认 {DEFAULT_QUALITY}，仅 jpg 格式有效）")
@click.option("--output-dir", type=click.Path(), default=None,
              help="输出目录（默认与输入同级的 exports/ 目录）")
def main(svg_source: str, fmt: str, dpi: int, quality: int, output_dir: str | None) -> None:
    """SVG → PNG/JPG 渲染器

    SVG_SOURCE 可以是单个 SVG 文件或包含 SVG 的目录。
    """
    source = Path(svg_source)

    # 确定输出目录
    if output_dir:
        out_dir = Path(output_dir)
    elif source.is_dir():
        out_dir = source / "exports"
    else:
        out_dir = source.parent / "exports"

    console.print(f"\n[bold cyan]AI Card 渲染器[/bold cyan]")
    console.print(f"  输入: {source}")
    console.print(f"  输出: {out_dir}")
    console.print(f"  格式: {fmt.upper()}, DPI: {dpi}" + (f", 质量: {quality}" if fmt == "jpg" else ""))
    console.print()

    if source.is_dir():
        results = batch_render(source, out_dir, fmt=fmt, dpi=dpi, quality=quality)
    elif source.is_file() and source.suffix == ".svg":
        output = render_svg_to_image(source, out_dir, fmt=fmt, dpi=dpi, quality=quality)
        results = [output]
    else:
        console.print(f"[red]✗ 不支持的输入: {source}（需要 SVG 文件或目录）[/red]")
        sys.exit(1)

    # 结果汇总
    if results:
        table = Table(title="渲染结果", show_lines=False)
        table.add_column("#", style="dim", width=4)
        table.add_column("文件", style="green")
        table.add_column("大小", style="cyan", justify="right")

        for i, path in enumerate(results, 1):
            size_kb = path.stat().st_size / 1024
            table.add_row(str(i), path.name, f"{size_kb:.1f} KB")

        console.print(table)
        console.print(f"\n[bold green]✓ 共渲染 {len(results)} 张图片[/bold green]\n")
    else:
        console.print("[yellow]未生成任何文件[/yellow]")
        sys.exit(1)


if __name__ == "__main__":
    main()
