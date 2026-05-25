"""
AI Card 质量检查器

职责：对生成的 SVG 文件进行质量验证 —
  1. 尺寸校验（是否匹配画布规格）
  2. 字体校验（引用的字体是否在设计系统中）
  3. 颜色校验（使用的颜色是否属于选定配色方案）
  4. 结构校验（必需元素是否存在）

输出 PASS / WARN / FAIL 质量报告。
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

import click
from rich.console import Console
from rich.table import Table

# 动态添加技能根目录到 sys.path，保证无论是作为 CLI 独立执行还是被外部调用均可正确定位 scripts 包
_CURRENT_DIR = Path(__file__).resolve().parent
_SKILL_ROOT = _CURRENT_DIR.parent
if str(_SKILL_ROOT) not in sys.path:
    sys.path.insert(0, str(_SKILL_ROOT))

from scripts.design_system import CANVAS_SPECS, PALETTES, TYPOGRAPHY, Palette, get_palette

console = Console()


# ── 检查结果等级 ──────────────────────────────────────────

class Severity(Enum):
    PASS = "PASS"
    WARN = "WARN"
    FAIL = "FAIL"


@dataclass
class CheckResult:
    """单条检查结果"""
    name: str
    severity: Severity
    message: str
    details: str = ""


@dataclass
class QualityReport:
    """质量报告"""
    file: str
    results: list[CheckResult] = field(default_factory=list)

    @property
    def overall(self) -> Severity:
        """总体评级：取所有结果中最严重的等级"""
        if any(r.severity == Severity.FAIL for r in self.results):
            return Severity.FAIL
        if any(r.severity == Severity.WARN for r in self.results):
            return Severity.WARN
        return Severity.PASS

    @property
    def pass_count(self) -> int:
        return sum(1 for r in self.results if r.severity == Severity.PASS)

    @property
    def warn_count(self) -> int:
        return sum(1 for r in self.results if r.severity == Severity.WARN)

    @property
    def fail_count(self) -> int:
        return sum(1 for r in self.results if r.severity == Severity.FAIL)


# ── 颜色提取正则 ──────────────────────────────────────────
_HEX_COLOR_RE = re.compile(r"#[0-9a-fA-F]{6}\b")
_SVG_NS = "{http://www.w3.org/2000/svg}"

# 允许的全局颜色（非配色方案相关的颜色：white, black, transparent 等）
_GLOBAL_COLORS = frozenset({
    "#ffffff", "#000000", "#fff", "#000",
    "none", "transparent",
})

# 设计系统中的合法字体关键词
_VALID_FONT_KEYWORDS: frozenset[str] = frozenset()


def _init_font_keywords() -> frozenset[str]:
    """从 TYPOGRAPHY 提取所有合法字体关键词"""
    global _VALID_FONT_KEYWORDS
    if not _VALID_FONT_KEYWORDS:
        keywords: set[str] = set()
        for family_str in (TYPOGRAPHY.title_family, TYPOGRAPHY.body_family):
            for part in family_str.split(","):
                cleaned = part.strip().strip("'\"").lower()
                if cleaned:
                    keywords.add(cleaned)
        _VALID_FONT_KEYWORDS = frozenset(keywords)
    return _VALID_FONT_KEYWORDS


# ═══════════════════════════════════════════════════════════
# 检查函数
# ═══════════════════════════════════════════════════════════

def check_dimensions(svg_content: str, expected_canvas: str = "card_34") -> CheckResult:
    """检查 SVG 尺寸是否匹配画布规格"""
    spec = CANVAS_SPECS.get(expected_canvas)
    if not spec:
        return CheckResult("尺寸检查", Severity.WARN, f"未知画布规格: {expected_canvas}")

    try:
        root = ET.fromstring(svg_content)
    except ET.ParseError as e:
        return CheckResult("尺寸检查", Severity.FAIL, f"SVG 解析失败: {e}")

    width_str = root.get("width", "0")
    height_str = root.get("height", "0")

    try:
        width = int(float(width_str))
        height = int(float(height_str))
    except ValueError:
        return CheckResult("尺寸检查", Severity.FAIL,
                           f"无法解析尺寸: width={width_str}, height={height_str}")

    if width == spec.width and height == spec.height:
        return CheckResult("尺寸检查", Severity.PASS,
                           f"尺寸正确: {width}×{height}")

    return CheckResult("尺寸检查", Severity.FAIL,
                       f"尺寸不匹配: 实际 {width}×{height}，期望 {spec.width}×{spec.height}")


def check_fonts(svg_content: str) -> CheckResult:
    """检查字体引用是否存在于设计系统中"""
    valid_keywords = _init_font_keywords()

    # 提取所有 font-family 属性值
    font_re = re.compile(r'font-family="([^"]*)"')
    found_families = font_re.findall(svg_content)

    if not found_families:
        return CheckResult("字体检查", Severity.WARN, "未发现 font-family 声明")

    unknown_fonts: list[str] = []
    for family_str in found_families:
        # 逐个解析字体名
        parts = [p.strip().strip("'\"").lower() for p in family_str.split(",")]
        has_valid = any(p in valid_keywords for p in parts if p)
        if not has_valid:
            unknown_fonts.append(family_str)

    if unknown_fonts:
        unique = sorted(set(unknown_fonts))
        return CheckResult("字体检查", Severity.WARN,
                           f"发现 {len(unique)} 个未注册字体栈",
                           details=", ".join(unique))

    return CheckResult("字体检查", Severity.PASS,
                       f"所有 {len(found_families)} 处字体引用均合规")


def check_colors(svg_content: str, palette_id: str) -> CheckResult:
    """检查颜色是否属于选定配色方案"""
    palette = get_palette(palette_id)
    # 配色方案中的合法颜色
    valid_colors = {
        palette.background.lower(),
        palette.foreground.lower(),
        palette.accent.lower(),
        palette.muted.lower(),
    }

    # 提取 SVG 中所有 hex 颜色
    found_colors = {c.lower() for c in _HEX_COLOR_RE.findall(svg_content)}

    # 移除全局允许的颜色
    found_hex = found_colors - {c for c in _GLOBAL_COLORS if c.startswith("#")}

    # 检查是否有非法颜色
    # 纹理生成的中间色也是合法的（渐变端点），放宽为 WARN
    suspicious = found_hex - valid_colors
    if not suspicious:
        return CheckResult("颜色检查", Severity.PASS,
                           f"所有颜色均属于配色方案 '{palette_id}'")

    # 中间色（渐变端点）可能不在 4 个基础色中，降为 WARN
    return CheckResult("颜色检查", Severity.WARN,
                       f"发现 {len(suspicious)} 个非基础色（可能是纹理渐变中间色）",
                       details=", ".join(sorted(suspicious)))


def check_structure(svg_content: str) -> CheckResult:
    """
    根据 AI Card 最高宪法条款对生成的 SVG 进行多重硬性静态质量审计。
    
    校验内容：
      1. Unicode 带圈数字 (①②③等) -> 阻断 FAIL
      2. 原始未解析的高亮标记 ([[, ]]) -> 阻断 FAIL
      3. 页码格式是否零填充 (如 01 / 03) -> 阻断 FAIL
      4. 页脚组件元素完整性 (AI CARD 标识与 r="4.5" 品牌点) -> 阻断 FAIL
      5. 非第一页前导导航横线 (y1=92, y2=92, stroke-width=3) -> WARN
      6. 封面/收尾页右上角幽灵字装饰 (font-size=880, 低透明度) -> WARN
    """
    # 1. 违禁 Unicode 带圈数字阻断检查 (FAIL)
    circled_nums = re.findall(r"[\u2460-\u246f\u2470-\u247f\u2480-\u248f]", svg_content)
    if circled_nums:
        return CheckResult(
            "结构检查", 
            Severity.FAIL, 
            "带圈数字阻断", 
            details=f"发现违禁的带圈字符: {', '.join(circled_nums)}。在 Windows/CairoSVG 中极易产生乱码方块，请替换为标准数字（如 1., 2.）！"
        )

    # 2. 原始未解析的高亮标记检测 (FAIL)
    if "[[" in svg_content or "]]" in svg_content:
        return CheckResult(
            "结构检查", 
            Severity.FAIL, 
            "未解析高亮标记", 
            details="发现未解析的原始高亮括号语法 [[ 或 ]]，说明模板渲染引擎解析异常或文案高亮括号未成对闭合！"
        )

    # 3. 页码零填充格式检测 (FAIL)
    page_match = re.search(r"\b\d{2} / \d{2}\b", svg_content)
    if not page_match:
        return CheckResult(
            "结构检查", 
            Severity.FAIL, 
            "页码格式错误", 
            details="未发现合规的两位零填充页码编号（如 '01 / 03'），斜杠两侧必须包含空格，严禁带圈数字！"
        )
    page_str = page_match.group(0)

    # 4. 页脚规范元素检查 (FAIL)
    if "AI CARD" not in svg_content or 'r="4.5"' not in svg_content:
        return CheckResult(
            "结构检查", 
            Severity.FAIL, 
            "页脚不合规", 
            details="未包含品牌文字 AI CARD 或 r='4.5' 品牌点。必须使用统一页脚组件 {% include '_footer.svg.j2' %}，严禁内联！"
        )

    # 5. 导航条横线检查 (WARN)
    # 若不是 01 页码，则为内容页或收尾页，需要有导航条前导线（y=92, 粗度 3px）
    if not page_str.startswith("01 /"):
        has_nav_line = ('y1="92"' in svg_content or 'y="92"' in svg_content) and 'stroke-width="3"' in svg_content
        if not has_nav_line:
            return CheckResult(
                "结构检查", 
                Severity.WARN, 
                "缺失导航前导线", 
                details="非第一页（非封面）缺失符合宪法 §4 的 y=92、粗度 3px 的圆角前导横线导航！"
            )

    # 6. 背景幽灵字检查 (WARN)
    # 封面和收尾页必须包含右上角高溢出背景巨型大字（font-size="880" 级，低不透明度）
    is_cover = page_str.startswith("01 /")
    parts = page_str.split(" / ")
    is_closing = len(parts) == 2 and parts[0] == parts[1]
    
    if is_cover or is_closing:
        # 大约检测字号 800-900 之间的超大字体属性，且不透明度低（0.04-0.06）
        has_ghost_char = 'font-size="880"' in svg_content or 'font-size="850"' in svg_content
        if not has_ghost_char:
            return CheckResult(
                "结构检查", 
                Severity.WARN, 
                "缺失背景幽灵字", 
                details="封面或收尾页可能缺失符合宪法 §7 的右上角高溢出、低透明度背景巨型中文字（字号 880 左右）！"
            )

    # 7. 高危易乱码逻辑字符拦截 (FAIL)
    # 不允许在 SVG 内容中出现 ≠, ≈, ≤, ≥, ± 等极易导致 CairoSVG 渲染乱码的数学符号
    unsafe_symbols = re.findall(r"[≠≈≤≥±]", svg_content)
    if unsafe_symbols:
        return CheckResult(
            "结构检查",
            Severity.FAIL,
            "高危易乱码符号阻断",
            details=f"发现易在 CairoSVG 渲染中产生乱码的逻辑符号: {', '.join(set(unsafe_symbols))}。请替换为对应的中文（如 '不等同于', '约等于', '小于等于', '大于等于', '正负'）！"
        )

    return CheckResult("结构检查", Severity.PASS, "所有必需元素与最高宪法条款均合规")


def check_text_overflow(svg_content: str, expected_canvas: str = "card_34") -> CheckResult:
    """
    检查 SVG 中的文本节点是否发生物理溢出（超出了画布规格的宽度限制）。
    """
    spec = CANVAS_SPECS.get(expected_canvas)
    width = spec.width if spec else 1080

    try:
        # 去掉 xmlns 命名空间，便于直接使用 ElementTree 解析
        xml_content = re.sub(r' xmlns="[^"]+"', '', svg_content, count=1)
        root = ET.fromstring(xml_content)
    except Exception as e:
        return CheckResult("溢出检查", Severity.FAIL, f"SVG XML 解析失败: {e}")

    overflow_details: list[str] = []

    for text_node in root.findall(".//text"):
        # 1. 背景幽灵字免检防御：过滤透明度极低（<0.1）或字号巨大（>300）的背景大字
        opacity_str = text_node.get("opacity", "1.0")
        try:
            opacity = float(opacity_str)
        except ValueError:
            opacity = 1.0

        font_size_str = text_node.get("font-size", "16")
        try:
            font_size_clean = re.sub(r'[a-zA-Z]+', '', font_size_str)
            font_size = float(font_size_clean)
        except ValueError:
            font_size = 16.0

        if font_size > 300 or opacity < 0.1:
            continue

        # 2. 递归拼接节点与其所有子 tspan 节点的全部文本，智能清理 Jinja 模板缩进残留的换行和多余空格
        def get_all_text(node) -> str:
            chunks = []
            if node.text:
                chunks.append(node.text)
            for child in node:
                if child.text:
                    chunks.append(child.text)
                if child.tail:
                    chunks.append(child.tail)
            
            full_s = "".join(chunks)
            # 将换行、回车、制表符等替换为空格
            full_s = re.sub(r'[\r\n\t]+', ' ', full_s)
            # 折叠连续的空格为单个空格
            full_s = re.sub(r'\s+', ' ', full_s)
            # 智能剔除中文字符和全角标点之间的缩进残留空格
            full_s = re.sub(
                r'([\u4e00-\u9fff\u3000-\u303f\uff00-\uffef])\s+([\u4e00-\u9fff\u3000-\u303f\uff00-\uffef])',
                r'\1\2',
                full_s
            )
            return full_s.strip()

        full_text = get_all_text(text_node)
        if not full_text:
            continue

        # 3. 提取 x 坐标
        x_str = text_node.get("x", "0")
        try:
            x_val = float(x_str.split()[0])
        except (ValueError, IndexError):
            x_val = 0.0

        # 4. 计算文本的等效视觉长度（中文字符 1.0，半角/西文字符 0.5）
        visual_chars = sum(1.0 if ord(c) > 127 else 0.5 for c in full_text)
        
        # 中文字符通常约为字号的 0.95 倍宽度（包含默认字间距与 letter-spacing）
        text_width = visual_chars * font_size * 0.95

        # 5. 根据 text-anchor 确定右边界终点
        anchor = text_node.get("text-anchor", "start")
        if anchor == "middle":
            x_end = x_val + text_width / 2.0
        elif anchor == "end":
            x_end = x_val
        else:
            x_end = x_val + text_width

        # 6. 溢出边界判定（留 10px 容错空间防止微小数学误差）
        if x_end > width + 10:
            overflow_details.append(
                f"文字「{full_text[:12]}...」(字号 {font_size:.0f}) 右端点达 {x_end:.1f}px，超出了画布宽 {width}px"
            )

    if overflow_details:
        return CheckResult(
            "溢出检查",
            Severity.FAIL,
            "检测到文字物理溢出画布边界",
            details="; ".join(overflow_details)
        )

    return CheckResult("溢出检查", Severity.PASS, "无文字溢出，排版安全")


def check_orphan_words(svg_content: str) -> CheckResult:
    """
    检查 SVG 中的多行文本，确保不存在“孤字落单”（即最后一行只有一个汉字）的排版美学缺陷。
    """
    try:
        # 去掉 xmlns 命名空间，便于直接使用 ElementTree 解析
        xml_content = re.sub(r' xmlns="[^"]+"', '', svg_content, count=1)
        root = ET.fromstring(xml_content)
    except Exception as e:
        return CheckResult("排版检查", Severity.FAIL, f"SVG XML 解析失败: {e}")

    # 获取所有 text 节点
    text_nodes = root.findall(".//text")
    
    # 将 text 节点转换为易于 analysis 的列表
    texts_data = []
    for node in text_nodes:
        # 过滤背景巨型字 (font-size > 300) 或低不透明度装饰
        font_size_str = node.get("font-size", "16")
        try:
            font_size_clean = re.sub(r'[a-zA-Z]+', '', font_size_str)
            font_size = float(font_size_clean)
        except ValueError:
            font_size = 16.0
            
        opacity_str = node.get("opacity", "1.0")
        try:
            opacity = float(opacity_str)
        except ValueError:
            opacity = 1.0

        if font_size > 300 or opacity < 0.1:
            continue

        # 提取 x 和 y 坐标
        x_str = node.get("x", "0")
        y_str = node.get("y", "0")
        try:
            x_val = float(x_str.split()[0])
            y_val = float(y_str.split()[0])
        except (ValueError, IndexError):
            x_val = 0.0
            y_val = 0.0

        # 获取当前节点的直接文本 (不包括子节点)
        direct_text = (node.text or "").strip()
        
        # 收集子 tspan 的文本和坐标属性
        tspans = []
        for child in node.findall("tspan"):
            tspans.append({
                "text": (child.text or "").strip(),
                "x": child.get("x"),
                "y": child.get("y"),
                "dy": child.get("dy")
            })

        texts_data.append({
            "node": node,
            "text": direct_text,
            "x": x_val,
            "y": y_val,
            "font_size": font_size,
            "tspans": tspans
        })

    orphan_details: list[str] = []

    # 1. 检查同一个 <text> 节点内部的 <tspan> 折行
    for item in texts_data:
        tspans = item["tspans"]
        if tspans:
            # 过滤掉非换行的 tspan (有些 tspan 只是为了变色, 并没有换行即不带 x, y, dy)
            break_tspans = [t for t in tspans if t["x"] is not None or t["y"] is not None or t["dy"] is not None]
            if len(break_tspans) > 1:
                last_tspan = break_tspans[-1]
                last_text = last_tspan["text"]
                # 检查最后一个 tspan 长度是否为 1 且为中文字符
                if len(last_text) == 1 and '\u4e00' <= last_text <= '\u9fff':
                    parent_text = item["text"] + " " + " ".join(t["text"] for t in tspans)
                    orphan_details.append(
                        f"元素「{parent_text[:10]}...」内最后一行的 tspan 字「{last_text}」被孤立折行"
                    )

    # 2. 检查相邻的独立 <text> 节点折行（它们通过 loop.index0 * line_height 在不同 text 中渲染）
    # 我们按 x 排序再按 y 排序来识别折行段落
    sorted_texts = sorted(texts_data, key=lambda x: (x["x"], x["y"]))
    
    # 聚类相同 x 且 y 坐标连续相近的 text 节点
    groups = []
    current_group = []
    
    for item in sorted_texts:
        if not current_group:
            current_group.append(item)
        else:
            prev = current_group[-1]
            # 如果 x 坐标相同, 且 font_size 相同, 并且 y 坐标差值在 1.5 倍行距以内
            # 那么判定为属于同一个多行文本块
            line_height_limit = prev["font_size"] * 2.0
            if (abs(item["x"] - prev["x"]) < 1.0 and 
                abs(item["font_size"] - prev["font_size"]) < 1.0 and 
                0 < (item["y"] - prev["y"]) < line_height_limit):
                current_group.append(item)
            else:
                if len(current_group) > 1:
                    groups.append(current_group)
                current_group = [item]
    if len(current_group) > 1:
        groups.append(current_group)

    # 对每一组折行进行孤字检查
    for g in groups:
        # 获取这组文本的最后一行
        last_item = g[-1]
        last_text = last_item["text"]
        # 如果最后一行只有一个汉字
        if len(last_text) == 1 and '\u4e00' <= last_text <= '\u9fff':
            full_paragraph = " / ".join(x["text"] for x in g)
            orphan_details.append(
                f"段落「{full_paragraph}」的末尾字「{last_text}」被孤立折行"
            )

    if orphan_details:
        return CheckResult(
            "排版检查",
            Severity.FAIL,
            "检测到中文字符孤字折行排版缺陷",
            details="; ".join(orphan_details)
        )

    return CheckResult("排版检查", Severity.PASS, "未发现孤字折行，排版优雅")


# ═══════════════════════════════════════════════════════════
# 综合检查
# ═══════════════════════════════════════════════════════════

def run_quality_check(
    svg_path: Path,
    palette_id: str = "dark_ember",
    canvas: str = "card_34",
) -> QualityReport:
    """
    对单个 SVG 文件运行全部质量检查。

    返回:
        QualityReport 质量报告
    """
    svg_content = svg_path.read_text(encoding="utf-8")
    report = QualityReport(file=str(svg_path))

    report.results.append(check_dimensions(svg_content, canvas))
    report.results.append(check_fonts(svg_content))
    report.results.append(check_colors(svg_content, palette_id))
    report.results.append(check_structure(svg_content))
    report.results.append(check_text_overflow(svg_content, canvas))
    report.results.append(check_orphan_words(svg_content))

    return report


def batch_quality_check(
    svg_dir: Path,
    palette_id: str = "dark_ember",
    canvas: str = "card_34",
) -> list[QualityReport]:
    """批量质量检查目录下所有 SVG 文件"""
    svg_files = sorted(svg_dir.glob("*.svg"))
    return [run_quality_check(f, palette_id, canvas) for f in svg_files]


# ═══════════════════════════════════════════════════════════
# 报告输出
# ═══════════════════════════════════════════════════════════

_SEVERITY_STYLES = {
    Severity.PASS: "[bold green]PASS[/bold green]",
    Severity.WARN: "[bold yellow]WARN[/bold yellow]",
    Severity.FAIL: "[bold red]FAIL[/bold red]",
}


def print_report(report: QualityReport) -> None:
    """在终端中美化输出质量报告"""
    overall_style = _SEVERITY_STYLES[report.overall]
    console.print(f"\n{'─' * 60}")
    console.print(f"文件: [bold]{Path(report.file).name}[/bold]  总评: {overall_style}")

    table = Table(show_header=True, header_style="bold", show_lines=False, padding=(0, 1))
    table.add_column("检查项", width=12)
    table.add_column("结果", width=6)
    table.add_column("说明", min_width=30)
    table.add_column("详情", style="dim")

    for r in report.results:
        severity_str = _SEVERITY_STYLES[r.severity]
        table.add_row(r.name, severity_str, r.message, r.details or "—")

    console.print(table)


def print_summary(reports: list[QualityReport]) -> None:
    """输出批量检查汇总"""
    total = len(reports)
    passed = sum(1 for r in reports if r.overall == Severity.PASS)
    warned = sum(1 for r in reports if r.overall == Severity.WARN)
    failed = sum(1 for r in reports if r.overall == Severity.FAIL)

    console.print(f"\n{'═' * 60}")
    console.print(f"[bold]质量检查汇总[/bold]: 共 {total} 个文件")
    console.print(f"  [green]PASS: {passed}[/green]  [yellow]WARN: {warned}[/yellow]  [red]FAIL: {failed}[/red]")

    if failed > 0:
        console.print(f"\n[bold red]✗ 存在 {failed} 个文件未通过质量检查[/bold red]\n")
    elif warned > 0:
        console.print(f"\n[bold yellow]⚠ 全部通过但有 {warned} 个警告[/bold yellow]\n")
    else:
        console.print(f"\n[bold green]✓ 全部通过质量检查[/bold green]\n")


# ═══════════════════════════════════════════════════════════
# CLI 入口
# ═══════════════════════════════════════════════════════════

@click.command()
@click.argument("svg_source", type=click.Path(exists=True))
@click.option("--palette", type=str, default="dark_ember",
              help="配色方案 ID（默认 dark_ember）")
@click.option("--canvas", type=str, default="card_34",
              help="画布规格（默认 card_34）")
def main(svg_source: str, palette: str, canvas: str) -> None:
    """SVG 质量检查器

    SVG_SOURCE 可以是单个 SVG 文件或包含 SVG 的目录。
    """
    source = Path(svg_source)

    console.print(f"\n[bold cyan]AI Card 质量检查器[/bold cyan]")
    console.print(f"  检查目标: {source}")
    console.print(f"  配色方案: {palette}")
    console.print(f"  画布规格: {canvas}")

    if source.is_dir():
        reports = batch_quality_check(source, palette_id=palette, canvas=canvas)
    elif source.is_file() and source.suffix == ".svg":
        reports = [run_quality_check(source, palette_id=palette, canvas=canvas)]
    else:
        console.print(f"[red]✗ 不支持的输入: {source}[/red]")
        sys.exit(1)

    if not reports:
        console.print("[yellow]未找到 SVG 文件[/yellow]")
        sys.exit(1)

    for report in reports:
        print_report(report)

    print_summary(reports)

    # 退出码：有 FAIL 则退出 1
    if any(r.overall == Severity.FAIL for r in reports):
        sys.exit(1)


if __name__ == "__main__":
    main()
