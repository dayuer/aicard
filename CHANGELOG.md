# Changelog

All notable changes to this project will be documented in this file.

## [1.0.0] - 2026-05-25

### 🎉 Initial Release

#### Core Engine
- SVG-First 矢量渲染架构，Jinja2 模板驱动
- 14 套高级配色方案（默认 `dark_amber` 暗底琥珀金）
- 16 大内容分类体系（思维模型、商业洞察、AI 实践等）
- 300dpi CairoSVG 高清 PNG / JPEG 渲染
- DrawingML 半原生可编辑 PPTX 导出
- SVG 静态合规性质量检查（3 级校验）
- 文本溢出审计工具

#### Content
- 28 个内置知识卡片主题
- 6 种页面类型：封面、内容、收尾、金句、海报、数据页
- 7 条视觉宪法确保设计一致性

#### WeChat Integration
- 微信公众号「贴图」(newspic) 一键发布
- 永久素材自动上传 + 草稿创建 + 发布
- 48001 权限不足时自动降级为临时素材
- SEO 优化：标题 + 纯文本正文 + #话题标签#

#### Web Gallery
- 本地作品画廊预览（含配色方案切换）
- 一键发布到微信公众号的 Web UI
- 内置预览服务器（preview_server.py）

#### CLI Tools
- `batch_render.py` — 批量多主题渲染
- `build_gallery.py` — 画廊数据构建
- `run_test.py` — 端到端测试
- 各核心模块均支持独立 CLI 调用
