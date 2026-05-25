# Contributing to AI Card

感谢你有兴趣为 AI Card 做出贡献！

## 开发环境

```bash
git clone https://github.com/dayuer/aicard.git
cd aicard
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 提交前检查

提交 PR 前，请确保通过以下检查：

```bash
# 1. 端到端渲染测试
python3 run_test.py

# 2. 质量检查（应全部 PASS，纹理 WARN 除外）
python3 scripts/quality_check.py web/projects/first_principles/svg_output/ --palette dark_amber
```

## 代码规范

- **命名**：变量 / 函数 / 类名使用英文
- **注释**：代码注释、文档、日志使用中文
- **复杂度**：函数不超过 20 行，缩进不超过 3 层
- **设计**：遵循 7 条宪法条款（详见 README.md）

## 添加新主题

1. 在 `topics/` 下创建 JSON 配置文件
2. 在 `web/projects/{topic_id}/` 下创建 `content.json`
3. 运行 `python3 batch_render.py --ids your_topic` 验证渲染
4. 运行质量检查确保 PASS

## 添加新模板

1. 在 `templates/` 下创建 `.svg.j2` 模板文件
2. 在 `templates/templates_index.json` 中注册模板
3. 在 `template_engine.py` 中挂载内容提取逻辑
4. 运行质量检查验证合规性

## 报告问题

请在 [GitHub Issues](https://github.com/dayuer/aicard/issues) 提交 Bug 报告或功能建议。
