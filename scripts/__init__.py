"""
AI Card 核心脚本包

公共 API:
    渲染管线: render_card_svg, render_card_set, save_svg, list_templates
    设计系统: get_palette, list_palettes, TYPOGRAPHY, CANVAS_SPECS, generate_texture_svg
    分类体系: get_category, list_categories, get_template_sequence
    图片渲染: render_svg_to_png, render_svg_to_image, batch_render
    PPTX 导出: export_pptx
    质量检查: run_quality_check, batch_quality_check
"""

from .design_system import (
    CANVAS_SPECS,
    DEFAULT_CANVAS,
    PALETTES,
    TYPOGRAPHY,
    CanvasSpec,
    Palette,
    Typography,
    generate_texture_svg,
    get_palette,
    hex_to_rgb,
    list_palettes,
    mix_color,
)

from .categories import (
    CATEGORIES,
    Category,
    Scenario,
    get_category,
    get_template_sequence,
    list_categories,
)

from .template_engine import (
    list_templates,
    render_card_set,
    render_card_svg,
    save_svg,
)

from .render_card import (
    batch_render,
    convert_png_to_jpg,
    render_svg_to_image,
    render_svg_to_png,
)

from .export_pptx import export_pptx

from .quality_check import (
    QualityReport,
    Severity,
    batch_quality_check,
    run_quality_check,
)

__all__ = [
    # 设计系统
    "CANVAS_SPECS", "DEFAULT_CANVAS", "PALETTES", "TYPOGRAPHY",
    "CanvasSpec", "Palette", "Typography",
    "generate_texture_svg", "get_palette", "hex_to_rgb", "list_palettes", "mix_color",
    # 分类体系
    "CATEGORIES", "Category", "Scenario",
    "get_category", "get_template_sequence", "list_categories",
    # 模板引擎
    "list_templates", "render_card_set", "render_card_svg", "save_svg",
    # 图片渲染
    "batch_render", "convert_png_to_jpg", "render_svg_to_image", "render_svg_to_png",
    # PPTX 导出
    "export_pptx",
    # 质量检查
    "QualityReport", "Severity", "batch_quality_check", "run_quality_check",
]
