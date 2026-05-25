"""
AI Card 设计系统 — 配色方案、字体栈、纹理生成

所有设计 Token 的 Python 表示。SVG 模板渲染时从此处获取参数。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal


@dataclass(frozen=True)
class Palette:
    """配色方案"""
    id: str
    name: str
    mode: Literal["dark", "light"]
    background: str
    foreground: str
    accent: str
    muted: str


# 预设配色方案 — 12 套
PALETTES: dict[str, Palette] = {
    # 暗色系
    "dark_ember": Palette(
        id="dark_ember", name="暗焰", mode="dark",
        background="#1a1712", foreground="#efe6d4",
        accent="#e0633f", muted="#8d8472",
    ),
    "dark_amber": Palette(
        id="dark_amber", name="琥珀", mode="dark",
        background="#1a1712", foreground="#efe6d4",
        accent="#d4a048", muted="#8d8472",
    ),
    "dark_navy": Palette(
        id="dark_navy", name="深蓝", mode="dark",
        background="#16203a", foreground="#e8ebf4",
        accent="#e0b24a", muted="#7e87a1",
    ),
    "dark_forest": Palette(
        id="dark_forest", name="墨林", mode="dark",
        background="#1f3a2e", foreground="#eef2ea",
        accent="#e8b53c", muted="#8aa394",
    ),
    "dark_plum": Palette(
        id="dark_plum", name="暗梅", mode="dark",
        background="#2b1a2a", foreground="#f1e6ee",
        accent="#e3a9c4", muted="#a98ea4",
    ),
    "dark_slate": Palette(
        id="dark_slate", name="石板", mode="dark",
        background="#1d242b", foreground="#e7ecef",
        accent="#dfa23e", muted="#8a96a0",
    ),
    "dark_teal": Palette(
        id="dark_teal", name="深青", mode="dark",
        background="#0e5347", foreground="#eef4f0",
        accent="#f0c552", muted="#7fa498",
    ),
    # 亮色系
    "light_parchment": Palette(
        id="light_parchment", name="羊皮纸", mode="light",
        background="#f3f0e8", foreground="#252119",
        accent="#1f6f5c", muted="#857d6c",
    ),
    "light_sage": Palette(
        id="light_sage", name="鼠尾草", mode="light",
        background="#e4e7dc", foreground="#272a20",
        accent="#b5532f", muted="#7c8071",
    ),
    "light_linen": Palette(
        id="light_linen", name="亚麻", mode="light",
        background="#f4f2ec", foreground="#19170f",
        accent="#c0402a", muted="#8a8475",
    ),
    "light_sand": Palette(
        id="light_sand", name="沙岩", mode="light",
        background="#efe9db", foreground="#2c2823",
        accent="#b8862f", muted="#7a7264",
    ),
    "light_cream": Palette(
        id="light_cream", name="奶油", mode="light",
        background="#f5f0e6", foreground="#1e1c16",
        accent="#2a7a63", muted="#8c8574",
    ),
    "light_mist": Palette(
        id="light_mist", name="薄雾", mode="light",
        background="#eef1f4", foreground="#1a1e24",
        accent="#3a6ea5", muted="#7a8694",
    ),
    # 特殊色系（行动激励类反转设计）
    "terracotta": Palette(
        id="terracotta", name="赤陶", mode="dark",
        background="#b9573a", foreground="#fbf2e6",
        accent="#1c140e", muted="#e6c0aa",
    ),
}


@dataclass(frozen=True)
class Typography:
    """字体配置"""
    # 衬线字体栈（标题 / 金句 / 大字排版）
    title_family: str = "'Songti SC', 'Noto Serif SC', 'Source Han Serif SC', Georgia, serif"
    # 无衬线字体栈（正文 / 标签 / 说明）
    body_family: str = "'PingFang SC', 'Noto Sans SC', 'Microsoft YaHei', 'Hiragino Sans GB', system-ui, sans-serif"

    # 各元素字号 (px)
    bg_deco_size: int = 660       # 背景装饰大字
    title_size: int = 158         # 卡片主标题
    quote_size: int = 74          # 金句引文
    poster_headline: int = 90    # 海报主文案
    subtitle_size: int = 40       # 副标题描述
    label_size: int = 27          # 分类标签
    brand_size: int = 21          # 底部品牌行
    quote_mark_size: int = 440    # 引号装饰字号


# 全局字体配置实例
TYPOGRAPHY = Typography()


@dataclass(frozen=True)
class CanvasSpec:
    """画布规格"""
    id: str
    width: int
    height: int
    label: str


# 画布尺寸
CANVAS_SPECS: dict[str, CanvasSpec] = {
    "card_34": CanvasSpec(id="card_34", width=1080, height=1440, label="3:4 竖版卡片"),
    "card_169": CanvasSpec(id="card_169", width=1920, height=1080, label="16:9 横版"),
    "card_11": CanvasSpec(id="card_11", width=1080, height=1080, label="1:1 正方形"),
}

DEFAULT_CANVAS = "card_34"


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    """#rrggbb → (r, g, b)"""
    h = hex_color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def mix_color(base: str, mixer: str, ratio: float) -> str:
    """
    简单颜色混合: base × (1-ratio) + mixer × ratio
    ratio: 0.0 = 纯 base, 1.0 = 纯 mixer
    """
    r1, g1, b1 = hex_to_rgb(base)
    r2, g2, b2 = hex_to_rgb(mixer)
    r = int(r1 * (1 - ratio) + r2 * ratio)
    g = int(g1 * (1 - ratio) + g2 * ratio)
    b = int(b1 * (1 - ratio) + b2 * ratio)
    return f"#{r:02x}{g:02x}{b:02x}"


def generate_texture_svg(palette: Palette, width: int, height: int) -> str:
    """
    生成三层纹理的 SVG <defs> + <rect> 代码。
    经典的三层叠加：光晕 + 点阵 + 底色渐变。
    """
    # 颜色预计算
    bg = palette.background
    accent = palette.accent
    muted = palette.muted
    # 渐变端点
    grad_light = mix_color(bg, "#ffffff", 0.07)
    grad_dark = mix_color(bg, "#000000", 0.16)
    # 光晕颜色 (accent 12% 不透明度)
    glow_r, glow_g, glow_b = hex_to_rgb(accent)
    # 点阵颜色 (muted 12% 不透明度)
    dot_r, dot_g, dot_b = hex_to_rgb(muted)

    return f'''<defs>
  <!-- Layer 3: 底色渐变 -->
  <linearGradient id="bg-gradient" x1="0%" y1="0%" x2="64%" y2="100%"
                  gradientTransform="rotate(152)">
    <stop offset="0%" stop-color="{grad_light}"/>
    <stop offset="47%" stop-color="{bg}"/>
    <stop offset="100%" stop-color="{grad_dark}"/>
  </linearGradient>
  <!-- Layer 1: 光晕 -->
  <radialGradient id="bg-glow" cx="78%" cy="10%" rx="58%" ry="44%">
    <stop offset="0%" stop-color="rgba({glow_r},{glow_g},{glow_b},0.12)"/>
    <stop offset="72%" stop-color="transparent"/>
  </radialGradient>
  <!-- Layer 2: 点阵 -->
  <pattern id="bg-dots" width="48" height="48" patternUnits="userSpaceOnUse">
    <circle cx="24" cy="24" r="1.5" fill="rgba({dot_r},{dot_g},{dot_b},0.12)"/>
  </pattern>
</defs>
<!-- 背景三层叠加 -->
<rect width="{width}" height="{height}" fill="url(#bg-gradient)"/>
<rect width="{width}" height="{height}" fill="url(#bg-dots)"/>
<rect width="{width}" height="{height}" fill="url(#bg-glow)"/>
<!-- 装饰边框 -->
<rect x="30" y="30" width="{width - 60}" height="{height - 60}"
      fill="none" stroke="rgba({dot_r},{dot_g},{dot_b},0.20)"
      stroke-width="1" rx="3"/>'''


def get_palette(palette_id: str) -> Palette:
    """获取指定配色方案，未找到则返回默认"""
    return PALETTES.get(palette_id, PALETTES["dark_ember"])


def list_palettes() -> list[dict]:
    """列出所有配色方案（供 CLI 展示）"""
    return [
        {
            "id": p.id,
            "name": p.name,
            "mode": p.mode,
            "colors": {
                "background": p.background,
                "foreground": p.foreground,
                "accent": p.accent,
                "muted": p.muted,
            },
        }
        for p in PALETTES.values()
    ]
