"""
AI Card SVG 模板引擎

职责：加载 Jinja2 SVG 模板，注入设计系统 Token（配色、字体、纹理），
输出完整 SVG 字符串。支持单张渲染和整组批量渲染。

高亮语法：文本中用 [[关键词]] 标记需要用 accent 色渲染的片段。
"""

from __future__ import annotations

import json
import re
import textwrap
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .design_system import (
    CANVAS_SPECS,
    DEFAULT_CANVAS,
    TYPOGRAPHY,
    CanvasSpec,
    Palette,
    generate_texture_svg,
    get_palette,
)
from .categories import get_category, get_template_sequence

# ── 路径常量 ──────────────────────────────────────────────
_SCRIPTS_DIR = Path(__file__).resolve().parent
_TEMPLATES_DIR = _SCRIPTS_DIR.parent / "templates"
_INDEX_PATH = _TEMPLATES_DIR / "templates_index.json"

# ── 模板类型 ──────────────────────────────────────────────
TEMPLATE_TYPES = frozenset({"cover", "quote", "poster", "content", "data", "closing"})

# ── 文本自动折行宽度（按模板类型，单位：字符数） ──────────
_WRAP_WIDTHS: dict[str, int] = {
    "title": 6,        # 封面标题每行 ~6 个中文字
    "subtitle": 20,    # 副标题每行 ~20 字
    "quote": 14,       # 金句每行 ~14 字
    "headline": 10,    # 海报主文案每行 ~10 字
    "subline": 18,     # 海报副文案每行 ~18 字
    "body": 22,        # 正文每行 ~22 字
    "closing": 14,     # 收尾金句每行 ~14 字
}



def _wrap_lines(text: str, width: int) -> list[str]:
    """中文文本按字符宽度折行（兼容英文空格分词），并完美防御“孤字成行”排版缺陷"""
    if not text:
        return []
    lines = textwrap.wrap(text, width=width, break_long_words=True, break_on_hyphens=False)
    
    # 防御“孤字落单”：如果有多行，且最后一行只有一个字符（排除空白字符后）
    if len(lines) > 1 and len(lines[-1].strip()) == 1:
        total_len = sum(len(line) for line in lines)
        # 策略 1：如果是两行且总字数较短（不超过折行宽度的 1.5 倍或 width + 2），我们直接拉回为单行不折行
        # 例如 "艾森豪威尔矩阵" 7个字，折行宽度 6，直接在一行内显示，让智能字号收缩处理
        if len(lines) == 2 and total_len <= max(width + 2, int(width * 1.5)):
            return [text]
        
        # 策略 2：如果有多行或总字数较长，我们从倒数第二行“借”一个字符到最后一行，形成视觉平衡
        prev_line = lines[-2]
        last_line = lines[-1]
        if len(prev_line) > 1:
            borrowed = prev_line[-1]
            lines[-2] = prev_line[:-1]
            lines[-1] = borrowed + last_line
            
    return lines


# ── 高亮标记解析 ────────────────────────────────────────────
_HL_PATTERN = re.compile(r'\[\[(.*?)\]\]')


def _parse_highlight_segments(text: str, accent_color: str) -> list[dict]:
    """
    将含 [[高亮]] 标记的文本解析为 segments 列表。
    每个 segment: {"text": str, "fill": str | None}
    fill 为 None 时使用默认颜色（由模板的 fill 属性决定）。
    """
    segments: list[dict] = []
    parts = _HL_PATTERN.split(text)
    for i, part in enumerate(parts):
        if not part:
            continue
        if i % 2 == 0:
            segments.append({"text": part, "fill": None})
        else:
            segments.append({"text": part, "fill": accent_color})
    return segments or [{"text": text, "fill": None}]


def _parse_rich_lines(
    lines: list[str],
    accent_color: str,
) -> list[list[dict]]:
    """
    将多行文本（每行可含 [[高亮]] 标记）解析为二维 segments 结构。
    返回: [[{"text": ..., "fill": ...}, ...], ...]
    """
    return [_parse_highlight_segments(line, accent_color) for line in lines]


# ═══════════════════════════════════════════════════════════
# 模板注册表
# ═══════════════════════════════════════════════════════════

class TemplateIndex:
    """模板注册表：从 templates_index.json 加载元数据"""

    def __init__(self, index_path: Path = _INDEX_PATH) -> None:
        self._path = index_path
        self._data: dict[str, Any] = {}
        self._load()

    def _load(self) -> None:
        if not self._path.exists():
            raise FileNotFoundError(f"模板索引文件不存在: {self._path}")
        with self._path.open("r", encoding="utf-8") as f:
            raw = json.load(f)
        self._data = raw.get("templates", {})

    def get_template_file(self, template_type: str) -> str:
        """获取模板 Jinja2 文件名"""
        entry = self._data.get(template_type)
        if not entry:
            raise ValueError(f"未知模板类型: {template_type}，可选: {list(self._data)}")
        return entry["file"]

    def get_slots(self, template_type: str) -> list[str]:
        """获取模板内容槽位列表"""
        entry = self._data.get(template_type, {})
        return entry.get("slots", [])

    def list_templates(self) -> list[dict]:
        """列出所有已注册模板"""
        return [
            {"type": k, "label": v["label"], "slots": v["slots"]}
            for k, v in self._data.items()
        ]


# 全局实例（懒加载友好）
_template_index: TemplateIndex | None = None


def _get_index() -> TemplateIndex:
    global _template_index
    if _template_index is None:
        _template_index = TemplateIndex()
    return _template_index


# ═══════════════════════════════════════════════════════════
# Jinja2 环境
# ═══════════════════════════════════════════════════════════

def _create_jinja_env() -> Environment:
    """创建配置了模板目录的 Jinja2 环境"""
    return Environment(
        loader=FileSystemLoader(str(_TEMPLATES_DIR)),
        autoescape=select_autoescape(disabled_extensions=(".svg.j2",)),
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
    )


# 全局 Jinja2 环境
_jinja_env: Environment | None = None


def _get_env() -> Environment:
    global _jinja_env
    if _jinja_env is None:
        _jinja_env = _create_jinja_env()
    return _jinja_env


# ═══════════════════════════════════════════════════════════
# 上下文构建器 — 将原始 content dict 转换为模板变量
# ═══════════════════════════════════════════════════════════

def _build_context(
    template_type: str,
    content: dict[str, Any],
    palette: Palette,
    canvas: CanvasSpec,
    page_index: int = 1,
    total_pages: int = 1,
) -> dict[str, Any]:
    """
    构建模板渲染上下文。
    根据不同模板类型从 content dict 中提取字段并预处理（折行等）。
    """
    # 公共变量
    ctx: dict[str, Any] = {
        "width": canvas.width,
        "height": canvas.height,
        "palette": palette,
        "typo": TYPOGRAPHY,
        "texture": generate_texture_svg(palette, canvas.width, canvas.height),
        "page_label": f"{page_index:02d} / {total_pages:02d}",
        "category_label": content.get("category_label", ""),
        "topic_en": content.get("topic_en", ""),
    }

    accent = palette.accent

    if template_type == "cover":
        title = content.get("title", "")
        title_lines = _wrap_lines(title, _WRAP_WIDTHS["title"])
        ctx["title_lines"] = title_lines
        ctx["subtitle_lines"] = _wrap_lines(content.get("subtitle", ""), _WRAP_WIDTHS["subtitle"])
        ctx["brand_name"] = content.get("brand_name", "AI CARD")
        ctx["bg_char"] = title[0] if title else ""

        # 智能防溢出字号收缩算法：根据每行等效视觉长度（中文 1.0，英文/半角 0.5）计算最优字号
        def visual_length(s: str) -> float:
            return sum(1.0 if ord(c) > 127 else 0.5 for c in s)

        max_visual_len = max((visual_length(line) for line in title_lines), default=0.0)
        default_title_size = TYPOGRAPHY.title_size  # 158
        safe_width = canvas.width - 144  # 画布两侧留足 72px 边距，可用安全宽度为 936px
        if max_visual_len > 0:
            calculated_size = safe_width / max_visual_len
            ctx["title_size"] = min(default_title_size, max(110, int(calculated_size)))
        else:
            ctx["title_size"] = default_title_size

    elif template_type == "quote":
        # 支持 [[高亮]] 语法，解析为富文本行
        quote_lines = content.get("quote_lines", [])
        if not quote_lines:
            raw_q = content.get("quote_text", "")
            quote_lines = _wrap_lines(raw_q, _WRAP_WIDTHS["quote"]) if raw_q else []
        ctx["quote_rich_lines"] = _parse_rich_lines(quote_lines, accent)
        ctx["author"] = content.get("author", "")
        ctx["source"] = content.get("source", "")

    elif template_type == "poster":
        # 支持 [[高亮]] 语法，解析为富文本行
        headline_lines = content.get("headline_lines", [])
        if not headline_lines:
            raw_h = content.get("headline", "")
            headline_lines = _wrap_lines(raw_h, _WRAP_WIDTHS["headline"]) if raw_h else []
        ctx["headline_rich_lines"] = _parse_rich_lines(headline_lines, accent)
        ctx["subline_lines"] = _wrap_lines(content.get("subline", ""), _WRAP_WIDTHS["subline"])
        ctx["cta"] = content.get("cta", "")
        # 背景幽灵字：取主文案首字
        first_hl = headline_lines[0] if headline_lines else ""
        clean_h = _HL_PATTERN.sub(r'\1', first_hl)
        ctx["bg_char"] = clean_h[0] if clean_h else ""

    elif template_type == "content":
        # 导航条
        ctx["nav_title"] = content.get("nav_title", "")
        ctx["page_type_label"] = content.get("page_type_label", "要点")
        # 引导语（支持高亮 + 预分行）
        heading_lines = content.get("heading_lines", [])
        if not heading_lines:
            # 向后兼容：旧 heading 字段
            h = content.get("heading", "")
            heading_lines = [h] if h else []
        ctx["heading_rich_lines"] = _parse_rich_lines(heading_lines, accent)
        # 要点列表：优先纯字符串列表，向后兼容 [{label, desc}]
        raw_items = content.get("bullet_items", [])
        if raw_items and isinstance(raw_items[0], str):
            ctx["bullet_items"] = raw_items
        else:
            # 向后兼容：合并 label + desc 为单行
            ctx["bullet_items"] = [
                f"{it.get('label', '')}——{it.get('desc', '')}" if it.get('desc') else it.get('label', '')
                for it in raw_items
            ]

    elif template_type == "data":
        # 导航条（§4 宪法：data 页视为内容页，需要导航）
        ctx["nav_title"] = content.get("nav_title", "")
        ctx["page_type_label"] = content.get("page_type_label", "数 据")
        ctx["heading"] = content.get("heading", "")
        
        # 智能数据解析：将 value 拆分为数值部分和单位后缀部分，提供极高水准的数据大字混排微调
        raw_items = content.get("data_items", [])
        processed_items = []
        for it in raw_items:
            item_copy = dict(it)
            val = str(item_copy.get("value", ""))
            match = re.match(r"^([0-9\.,\s\-\+]+)(.*)$", val)
            if match:
                num_part = match.group(1).strip()
                unit_part = match.group(2).strip()
                if num_part:
                    item_copy["val_number"] = num_part
                    item_copy["val_unit"] = unit_part
                    # 智能自适应数据大字后缀重心与基线微调
                    # 包含中文字符的单位（如 "年"、"亿"、"倍"），由于汉字字形天生饱满下沉，需上提 6px 才能与数字视觉重心契合
                    if any('\u4e00' <= char <= '\u9fff' for char in unit_part):
                        item_copy["val_dy"] = -6
                        item_copy["val_dx"] = 4
                    # 纯西文或符号单位（如 "%"、"x"），由于天然对齐西文基线，上提 2px 即可，防止上提过多变为空洞的“上标”
                    else:
                        item_copy["val_dy"] = -2
                        item_copy["val_dx"] = 4
                else:
                    item_copy["val_number"] = ""
                    item_copy["val_unit"] = ""
            else:
                item_copy["val_number"] = ""
                item_copy["val_unit"] = ""
            processed_items.append(item_copy)
        ctx["data_items"] = processed_items

    elif template_type == "closing":
        # 导航条
        ctx["nav_title"] = content.get("nav_title", "")
        ctx["page_type_label"] = content.get("page_type_label", "收尾")
        # 收尾金句（支持高亮 + 预分行）
        closing_lines = content.get("closing_lines", [])
        if not closing_lines:
            # 向后兼容：旧 closing_text 字段
            ct = content.get("closing_text", "")
            closing_lines = _wrap_lines(ct, _WRAP_WIDTHS["closing"]) if ct else []
        ctx["closing_rich_lines"] = _parse_rich_lines(closing_lines, accent)
        # 背景装饰大字
        first_line = closing_lines[0] if closing_lines else ""
        # 去除高亮标记后取首字
        clean = _HL_PATTERN.sub(r'\1', first_line)
        ctx["bg_char"] = clean[0] if clean else "·"

    else:
        raise ValueError(f"不支持的模板类型: {template_type}")

    return ctx


# ═══════════════════════════════════════════════════════════
# 核心渲染函数
# ═══════════════════════════════════════════════════════════

def render_card_svg(
    template_type: str,
    content: dict[str, Any],
    palette_id: str,
    canvas: str = DEFAULT_CANVAS,
    page_index: int = 1,
    total_pages: int = 1,
) -> str:
    """
    渲染单张卡片 SVG。

    参数:
        template_type: 模板类型 ("cover" | "quote" | "poster" | "content" | "data" | "closing")
        content:       内容字典，字段取决于模板类型
        palette_id:    配色方案 ID
        canvas:        画布规格 ID（默认 "card_34"）
        page_index:    当前页码
        total_pages:   总页数

    返回:
        完整 SVG 字符串
    """
    # 校验模板类型
    if template_type not in TEMPLATE_TYPES:
        raise ValueError(f"无效模板类型 '{template_type}'，可选: {sorted(TEMPLATE_TYPES)}")

    # 获取设计资源
    palette = get_palette(palette_id)
    canvas_spec = CANVAS_SPECS.get(canvas)
    if not canvas_spec:
        raise ValueError(f"无效画布规格 '{canvas}'，可选: {list(CANVAS_SPECS)}")

    # 获取模板文件名
    index = _get_index()
    template_file = index.get_template_file(template_type)

    # 构建上下文
    ctx = _build_context(
        template_type, content, palette, canvas_spec,
        page_index=page_index, total_pages=total_pages,
    )

    # Jinja2 渲染
    env = _get_env()
    template = env.get_template(template_file)
    return template.render(**ctx)


def render_card_set(
    topic: str,
    category_id: str,
    scenario_id: str,
    pages: list[dict[str, Any]],
    palette_id: str,
    canvas: str = DEFAULT_CANVAS,
) -> list[str]:
    """
    批量渲染一组卡片 SVG。

    根据分类 + 场景自动查询模板序列，逐页渲染。
    若 pages 长度与模板序列不匹配，以 pages 为准动态裁剪/扩展。

    参数:
        topic:        主题名称（用于补全封面标题）
        category_id:  分类 ID
        scenario_id:  场景 ID
        pages:        每页内容列表，每项为 {"type": "cover", ...content}
        palette_id:   配色方案 ID
        canvas:       画布规格 ID

    返回:
        多张 SVG 字符串列表
    """
    # 获取推荐的模板序列作为 fallback
    recommended_seq = get_template_sequence(category_id, scenario_id)

    # 获取分类信息（用于注入封面标签）
    cat = get_category(category_id)
    cat_label = cat.label if cat else ""
    cat_icon = cat.icon if cat else ""

    # 自动获取 global_topic_en，用于未指定 topic_en 的页面补全（§3 宪法防守）
    global_topic_en = ""
    for p in pages:
        if p.get("topic_en"):
            global_topic_en = p["topic_en"]
            break

    total = len(pages)
    results: list[str] = []

    for i, page in enumerate(pages):
        # 模板类型：优先取 page 指定的，fallback 到推荐序列
        ttype = page.get("type") or (recommended_seq[i] if i < len(recommended_seq) else "content")

        # 所有页面统一注入分类信息（§2 宪法：页脚一致性）
        page_content = dict(page)
        page_content.setdefault("category_label", cat_label)
        page_content.setdefault("topic_en", global_topic_en)

        # 封面额外补全
        if ttype == "cover":
            page_content.setdefault("title", topic)
            page_content.setdefault("category_icon", cat_icon)

        svg = render_card_svg(
            template_type=ttype,
            content=page_content,
            palette_id=palette_id,
            canvas=canvas,
            page_index=i + 1,
            total_pages=total,
        )
        results.append(svg)

    return results


# ═══════════════════════════════════════════════════════════
# 工具函数
# ═══════════════════════════════════════════════════════════

def list_templates() -> list[dict]:
    """列出所有已注册模板（供 CLI / API 调用）"""
    return _get_index().list_templates()


def save_svg(svg_content: str, output_path: str | Path) -> Path:
    """将 SVG 字符串写入文件"""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(svg_content, encoding="utf-8")
    return path
