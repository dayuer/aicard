# AI Card — 高美学知识卡片生成系统运作宪法

## 一、项目概览

**AI Card** 是专门用于批量生成高美学设计感、高视觉冲击力知识卡片的本地生成系统。设计美学实现了从**可编辑 SVG 源码**，到**社交媒体高清分享级 PNG**，再到**原生DrawingML可编辑 PPTX 原稿**的完整三级渲染管线。

系统深度适配 Agent-Native 工作流，AI Agent 可通过直观的命令行或 Python 脚本，以极其敏捷的方式产出惊艳、高品位的知识卡片素材。

---

## 二、目录结构

```
ai-card/
├── batch_render.py          # 全主题一键批量渲染入口
├── build_gallery.py         # 作品画廊数据生成器
├── run_test.py              # 端到端测试脚本
├── requirements.txt         # Python 依赖
│
├── topics/                  # 主题配置（JSON 元数据）
│   ├── antifragile.json     #   每文件：id, topic, topic_en, category_id, scenario_id, palette_id
│   ├── first_principles.json
│   └── ...                  #   共 28 个主题配置
│
├── scripts/                 # 核心引擎脚本
│   ├── __init__.py          #   包公共 API 导出
│   ├── template_engine.py   #   SVG 模板渲染引擎（Jinja2）
│   ├── design_system.py     #   配色、字体、纹理 Token 定义
│   ├── categories.py        #   16 大内容分类及场景配置
│   ├── render_card.py       #   SVG → PNG/JPG 300dpi 高清渲染（CairoSVG）
│   ├── export_pptx.py       #   DrawingML 可编辑 PPTX 导出
│   ├── quality_check.py     #   SVG 静态合规性质量检查
│   ├── topic_loader.py      #   主题 JSON 加载器（合并 config + content）
│   ├── audit_tools.py       #   文本溢出审计 & 渲染对齐检查工具
│   ├── wechat_publisher.py  #   微信公众号贴图(newspic)发布客户端
│   └── preview_server.py    #   本地预览服务器（含渲染/贴图发布 API）
│
├── templates/               # Jinja2 SVG 模板
│   ├── _footer.svg.j2       #   共用页脚组件（§2 宪法）
│   ├── templates_index.json #   模板注册表
│   ├── cover.svg.j2         #   封面模板
│   ├── content.svg.j2       #   内容页模板
│   ├── closing.svg.j2       #   收尾模板
│   ├── quote.svg.j2         #   金句模板
│   ├── poster.svg.j2        #   海报模板
│   ├── data.svg.j2          #   数据页模板
│   └── {type}/              #   各类型的静态参考 SVG
│
└── web/                     # 前端展示
    ├── index.html           #   作品画廊页面（含配色切换 + 微信发布 UI）
    ├── gallery_data.json    #   画廊元数据（由 build_gallery.py 生成）
    └── projects/            #   各主题项目目录
        └── {topic_id}/
            ├── content.json #   页面内容数据（版本管理）
            ├── svg_output/  #   渲染的 SVG（.gitignore 排除）
            └── exports/     #   PNG / PPTX 导出（.gitignore 排除）
```

---

## 三、常用命令

### 1. 虚拟环境与依赖
```bash
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. 全主题一键批量生成
```bash
# 列出支持的所有内置主题 ID 与对应的配色
python3 batch_render.py --list

# 一键批量生成所有主题（含 SVG 渲染、高清 PNG 以及质量静态校验）
python3 batch_render.py

# 仅渲染指定的若干个主题 ID（以空格分隔）
python3 batch_render.py --ids antifragile scarcity_mindset long_term_thinking
```

### 3. 作品画廊构建与本地预览
```bash
# 扫描 web/projects/ 并自动重新构建 web/gallery_data.json
python3 build_gallery.py

# 启动本地预览服务器以在浏览器中欣赏"作品走廊"
python3 -m http.server 8000 --directory web/
```

### 4. CLI 模块单独调用

#### 4.1 配色与分类查询
```bash
python3 scripts/design_system.py --list-palettes
python3 scripts/categories.py --list
```

#### 4.2 卡片渲染 (SVG → PNG / JPG)
```bash
python3 scripts/render_card.py web/projects/first_principles/svg_output/ --format png --output-dir web/projects/first_principles/exports/
```

#### 4.3 原生可编辑 PPTX 导出
```bash
python3 scripts/export_pptx.py web/projects/first_principles/ --output web/projects/first_principles/exports/first_principles.pptx
```

#### 4.4 静态质量合规性检查
```bash
python3 scripts/quality_check.py web/projects/first_principles/svg_output/ --palette dark_amber
```

#### 4.5 审计工具
```bash
python3 -m scripts.audit_tools overflow         # 全主题文本溢出审计
python3 -m scripts.audit_tools align <png路径>   # 渲染对齐检查
```

---

## 四、数据流

```
topics/*.json ──┐
                ├─→ topic_loader.py 合并 ──→ batch_render.py
content.json ───┘       │
                        ├─→ template_engine.py 注入 Token + 纹理 + 页脚 ──→ SVG
                        ├─→ quality_check.py 静态扫描 ──→ PASS / FAIL
                        ├─→ render_card.py (CairoSVG) ──→ 300dpi PNG
                        └─→ export_pptx.py (DrawingML) ──→ 可编辑 PPTX
```

---

## 五、编码规范与最高宪法（Constitution）

### 1. 基础规范
- **语言策略**：变量/函数/类名等使用英文标准命名；**代码注释、说明文档、错误日志和 trace 打印必须统一使用中文**。
- **内存与死代码**：清理所有废弃不用的辅助变量与辅助函数，保持引擎最轻量。
- **单卡路径防守**：`template_engine.py` 中的 `_build_context` 必须在公共区提取 `category_label` 和 `topic_en`，以防用户直接进行单卡渲染时，某些特殊分支（如 `quote` / `poster`）因变量缺失产生 Jinja 报错。

### 2. AI Card 7 条最高宪法条款

> [!IMPORTANT]
> **以下 7 条为视觉与生成质量的最高优先级准则，如有违反即判定为阻断性 Bug。**

#### §1 页码编号
- 格式必须为两位零填充：`01 / 03`，斜杠两侧必须有空格。
- **禁止**使用 Unicode 带圈字符（①②③）——在 Windows/CairoSVG 中渲染极易变为乱码方块。

#### §2 页脚统一
- 所有页面模板（无论封面还是收尾）必须使用以下共用组件引入页脚，**严禁内联页脚代码**：
  ```jinja
  {% include '_footer.svg.j2' %}
  ```
- 页脚分隔线 y 坐标固定为 `height - 148`，不透明度 `0.35`；分类英文名行 y 坐标为 `height - 114`；品牌点 dot (r=4.5) 位于 `(72, height - 72)`，加宽的大写 `AI CARD` (`letter-spacing: .2em`) 位于 `x=90, y=height-66`；页码右对齐，使用 `font-variant-numeric: tabular-nums` 防止宽度抖动。

#### §3 必传上下文变量
- `template_engine.py` 必须为每张卡片无差别注入：`page_label`、`category_label`、`topic_en`、`palette`、`typo`、`width` / `height`、以及三层叠加的 `texture` 底纹。

#### §4 导航条 (NavigationBar)
- content 页与 closing 页顶部必须存在横线前导导航：
  ```
  左侧: ── 主题名称 （前导横线 + nav_title，accent 色）
  右侧:      页面类型 （page_type_label，muted 色，如 "要 点" / "收 尾"）
  ```
- 前导横线 y=92，圆角端点，粗度为 3px。

#### §5 高亮标记
- 文案中统一使用 `[[高亮内容]]` 的语法。
- 模板通过 `heading_rich_lines` 自动解析为带有 `<tspan fill="palette.accent">高亮内容</tspan>` 的富文本。

#### §6 文案风格
- 封面使用口语化态度短句，去除生硬教条。
- 要点页字数精炼，单行利落，采用菱形列表。
- 收尾页以反问句有力收尾，形成闭环。

#### §7 色彩与幽灵字
- 默认色系首选 `dark_amber`（暗底琥珀金）。
- 封面和收尾页必须具备右上角高溢出、低透明度（`0.04~0.06`）的背景巨型中文字（即幽灵字，取自标题首字，如「第」字），大小通常为 `880px` 左右。

---

## 六、关键陷阱与防御方案

### 1. CairoSVG 字体渲染截断与回退
- **陷阱**：CairoSVG 是一款基于 PyCairo 的渲染器，对 CSS 支持有局限，特别是当系统缺少本地宋体或苹方字库时，会导致字形难看或发生位移。
- **防御**：在 `design_system.py` 的 `TYPOGRAPHY` 变量中预设了详尽的本地中文字体备用栈（宋体优先使用 `'Songti SC', 'Noto Serif SC', 'Source Han Serif SC'`；黑体优先 `'PingFang SC', 'Noto Sans SC'`），并带有标准的 `serif` / `sans-serif` 系统级回退。

### 2. 纯图片 PPTX 的不可编辑性与 DrawingML 突破
- **陷阱**：直接将 PNG 压入 PPTX 会造成幻灯片零编辑性。
- **防御**：`export_pptx.py` 采用半原生DrawingML技术：三层呼吸底纹以 Slide Background Image 贴合；核心文字使用 python-pptx 原生 TextFrame 动态生成。

### 3. XML/Jinja2 嵌套解析异常
- **陷阱**：`[[高亮标记]]` 包含非法 XML 字符时，SVG 的 XML 格式会被破坏。
- **防御**：`template_engine.py` 严格校验富文本 `tspan` 的标签闭合；`quality_check.py` 执行三级校验。

---

## 七、开发流程

```
[主题配置] ➜ 编写 topics/<id>.json 元数据
[内容构建] ➜ 编写 web/projects/<id>/content.json 页面数据
[批量渲染] ➜ batch_render.py 执行 SVG 渲染 → 质量检查 → PNG 高清导出
[画廊构建] ➜ build_gallery.py 生成 gallery_data.json
[本地预览] ➜ python3 -m http.server 8000 --directory web/
```

在提交任何针对 core engine 的 PR 之前，必须在本地运行并成功通过以下严格的校验链：
1. `flake8` / `black` 对格式严格整理
2. `python run_test.py` 并通过质量检查的 `PASS` 标准（除纹理渐变色等合理 WARN 之外）