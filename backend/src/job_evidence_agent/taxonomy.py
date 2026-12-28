"""一期固定的 AI 应用开发能力词典。"""

import re

CHINESE_KEYWORDS = ("性能", "部署", "接口", "测试", "数据库", "并发", "流式", "检索")

CAPABILITY_TERMS = {
    "fastapi": ("fastapi",),
    "docker": ("docker", "docker compose"),
    "python": ("python",),
    "react": ("react",),
    "typescript": ("typescript",),
    "rag": ("rag", "检索增强"),
    "langgraph": ("langgraph",),
}


def capability_tags(text: str) -> tuple[str, ...]:
    normalized = text.lower()
    return tuple(tag for tag, terms in CAPABILITY_TERMS.items() if any(term in normalized for term in terms))


def chinese_terms(query: str) -> list[str]:
    """检索和长文摘录使用相同的有界中文短语。"""
    query = query[:4000]
    terms = dict.fromkeys(term for term in CHINESE_KEYWORDS if term in query)
    for word in re.findall(r"[\u4e00-\u9fff]{2,}", query):
        for index in range(max(1, len(word) - 3)):
            terms[word[index:index + 4]] = None
            if len(terms) == 32:
                return list(terms)
    return list(terms)
