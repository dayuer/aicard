# CLAUDE.md

本文件是 Claude Code 的项目入口。

**在执行任何卡片生成任务前，你必须先阅读 [`skills/ai-card/SKILL.md`](skills/ai-card/SKILL.md)。** 该文件是唯一权威的工作流定义。

## 项目概览

AI Card 是一个 AI 驱动的知识卡片生成系统。Multi-format 输出：SVG（可编辑）→ PNG/JPG（可分享）→ PPTX（可演示）。

**核心管线**: `主题输入 → 分类/场景选择 → 配色确认 → Agent 逐页生成 SVG → 质量检查 → 渲染 PNG → 导出 PPTX`

> 你（Claude）就是内容引擎。本系统不调用外部 AI API，由你直接生成卡片内容和 SVG 代码。

## 快速开始

用户说「生成卡片」或给出一个主题时：

1. 阅读 `skills/ai-card/SKILL.md`
2. 按 Step 1~5 执行
3. 每步遵循 GATE 和 BLOCKING 标记

## 关键参考

| 文档 | 路径 | 用途 |
|------|------|------|
| 主工作流 | `skills/ai-card/SKILL.md` | 生成流程（必读） |
| 设计系统 | `skills/ai-card/references/design-system.md` | 配色/字体/纹理 |
| 分类体系 | `skills/ai-card/references/categories.md` | 内容分类/场景选择 |
| 模板索引 | `skills/ai-card/templates/templates_index.json` | 可用模板列表 |
