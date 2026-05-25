"""
AI Card 内容分类体系

完整设计的分类结构。
外部 Agent 生成内容时引用此结构决定卡片的叙事组合。
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Scenario:
    """场景类型——决定卡片版式与内容结构"""
    id: str
    label: str
    # 推荐的模板序列（封面 → 内容 → 收尾）
    template_sequence: list[str] = field(default_factory=list)
    page_count: int = 3


@dataclass(frozen=True)
class Category:
    """内容分类"""
    id: str
    label: str
    icon: str  # emoji 标识
    scenarios: list[Scenario] = field(default_factory=list)
    examples: list[str] = field(default_factory=list)


# 场景定义
SCENARIO_CONCEPT = Scenario(
    id="concept", label="概念解读",
    template_sequence=["cover", "content", "content", "closing"],
    page_count=4,
)
SCENARIO_QUOTE = Scenario(
    id="quote", label="金句解读",
    template_sequence=["quote", "content", "closing"],
    page_count=3,
)
SCENARIO_DATA = Scenario(
    id="data", label="数据",
    template_sequence=["cover", "data", "closing"],
    page_count=3,
)
SCENARIO_POSTER = Scenario(
    id="poster", label="海报",
    template_sequence=["poster", "poster", "poster"],
    page_count=3,
)
SCENARIO_LIST = Scenario(
    id="list", label="清单",
    template_sequence=["cover", "content", "closing"],
    page_count=3,
)
SCENARIO_FRAMEWORK = Scenario(
    id="framework", label="框架",
    template_sequence=["cover", "content", "content", "closing"],
    page_count=4,
)
SCENARIO_COMPARISON = Scenario(
    id="comparison", label="对比",
    template_sequence=["cover", "data", "closing"],
    page_count=3,
)
SCENARIO_MATRIX = Scenario(
    id="matrix", label="矩阵",
    template_sequence=["cover", "data", "closing"],
    page_count=3,
)
SCENARIO_MECHANISM = Scenario(
    id="mechanism", label="机制图解",
    template_sequence=["cover", "content", "content", "content", "closing"],
    page_count=5,
)
SCENARIO_FIELD_RESEARCH = Scenario(
    id="field_research", label="田野研究",
    template_sequence=["cover", "content", "content", "content", "closing"],
    page_count=5,
)
SCENARIO_KEYPOINTS = Scenario(
    id="keypoints", label="要点",
    template_sequence=["cover", "content", "content", "closing"],
    page_count=4,
)
SCENARIO_NOTES = Scenario(
    id="notes", label="笔记",
    template_sequence=["cover", "content", "content", "content", "content", "closing"],
    page_count=6,
)
SCENARIO_DATA_REVIEW = Scenario(
    id="data_review", label="数据解读",
    template_sequence=["cover", "data", "content", "content", "closing"],
    page_count=5,
)
SCENARIO_METHODOLOGY = Scenario(
    id="methodology", label="方法论",
    template_sequence=["cover", "content", "content", "content", "content", "closing"],
    page_count=6,
)
SCENARIO_MAGAZINE = Scenario(
    id="magazine", label="杂志解读",
    template_sequence=["cover", "content", "content", "content", "closing"],
    page_count=5,
)
SCENARIO_POPULAR = Scenario(
    id="popular_science", label="科普",
    template_sequence=["cover", "content", "closing"],
    page_count=3,
)


# 分类定义
CATEGORIES: dict[str, Category] = {
    "mental_model": Category(
        id="mental_model", label="思维模型", icon="🧠",
        scenarios=[SCENARIO_CONCEPT, SCENARIO_KEYPOINTS],
        examples=["反脆弱", "第一性原理", "奥卡姆剃刀"],
    ),
    "methodology": Category(
        id="methodology", label="方法论", icon="📋",
        scenarios=[SCENARIO_NOTES, SCENARIO_LIST, SCENARIO_FRAMEWORK, SCENARIO_METHODOLOGY],
        examples=["复盘四步法", "深度工作", "刻意练习"],
    ),
    "decision": Category(
        id="decision", label="决策", icon="⚖️",
        scenarios=[SCENARIO_MAGAZINE, SCENARIO_POSTER, SCENARIO_QUOTE],
        examples=["二阶思维", "机会成本", "沉没成本"],
    ),
    "cognition": Category(
        id="cognition", label="认知", icon="💡",
        scenarios=[SCENARIO_FIELD_RESEARCH, SCENARIO_COMPARISON, SCENARIO_POPULAR],
        examples=["稀缺心态", "成长型思维", "长期主义"],
    ),
    "business": Category(
        id="business", label="商业", icon="📊",
        scenarios=[SCENARIO_MECHANISM, SCENARIO_KEYPOINTS, SCENARIO_DATA],
        examples=["飞轮效应"],
    ),
    "behavioral_econ": Category(
        id="behavioral_econ", label="行为经济学", icon="🔬",
        scenarios=[SCENARIO_DATA, SCENARIO_MECHANISM],
        examples=["峰终定律"],
    ),
    "ai_practice": Category(
        id="ai_practice", label="AI 实践", icon="🤖",
        scenarios=[SCENARIO_METHODOLOGY, SCENARIO_QUOTE],
        examples=["上下文工程", "AI 幻觉"],
    ),
    "startup": Category(
        id="startup", label="创业", icon="🚀",
        scenarios=[SCENARIO_KEYPOINTS, SCENARIO_DATA_REVIEW],
        examples=["PMF（产品市场契合）"],
    ),
    "writing": Category(
        id="writing", label="写作/表达", icon="✍️",
        scenarios=[SCENARIO_FRAMEWORK, SCENARIO_QUOTE],
        examples=["结论先行", "删掉每一个多余的词"],
    ),
    "psychology": Category(
        id="psychology", label="心理学", icon="🧘",
        scenarios=[SCENARIO_QUOTE, SCENARIO_DATA],
        examples=["心流"],
    ),
    "efficiency": Category(
        id="efficiency", label="效率", icon="⚡",
        scenarios=[SCENARIO_DATA, SCENARIO_MATRIX, SCENARIO_LIST],
        examples=["二八法则", "艾森豪威尔矩阵"],
    ),
    "action": Category(
        id="action", label="行动激励", icon="🔥",
        scenarios=[SCENARIO_POSTER],
        examples=["现在就开始"],
    ),
    "learning": Category(
        id="learning", label="学习方法", icon="📚",
        scenarios=[SCENARIO_QUOTE, SCENARIO_LIST],
        examples=["费曼学习法"],
    ),
    "stoicism": Category(
        id="stoicism", label="斯多葛", icon="🏛️",
        scenarios=[SCENARIO_QUOTE],
        examples=["控制二分法"],
    ),
    "knowledge": Category(
        id="knowledge", label="知识科普", icon="🔖",
        scenarios=[SCENARIO_DATA],
        examples=["复利思维"],
    ),
    "finance": Category(
        id="finance", label="财报速览", icon="💰",
        scenarios=[SCENARIO_DATA_REVIEW],
        examples=["腾讯 2026 Q1 财报"],
    ),
}


def get_category(category_id: str) -> Category | None:
    return CATEGORIES.get(category_id)


def list_categories() -> list[dict]:
    """列出所有分类（供 CLI / API 展示）"""
    return [
        {
            "id": c.id,
            "label": c.label,
            "icon": c.icon,
            "scenarios": [
                {"id": s.id, "label": s.label, "page_count": s.page_count}
                for s in c.scenarios
            ],
            "examples": c.examples,
        }
        for c in CATEGORIES.values()
    ]


def get_template_sequence(category_id: str, scenario_id: str) -> list[str]:
    """获取指定分类 + 场景的模板序列"""
    cat = CATEGORIES.get(category_id)
    if not cat:
        return ["cover", "content", "closing"]
    for s in cat.scenarios:
        if s.id == scenario_id:
            return list(s.template_sequence)
    # 未匹配场景则返回该分类的第一个场景
    if cat.scenarios:
        return list(cat.scenarios[0].template_sequence)
    return ["cover", "content", "closing"]
