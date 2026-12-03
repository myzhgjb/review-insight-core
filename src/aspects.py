"""方面抽取与方面级情感（Aspect-Based Sentiment）。

把评论按标点切成短句，每个短句先判情感，再命中方面词典，
最后按方面聚合出提及次数、平均情感分和典型例句。
"""

from __future__ import annotations

import re

from .models import AspectSentiment, Review
from .sentiment import SentimentAnalyzer

ASPECT_KEYWORDS = {
    "质量": ("质量", "做工", "材质", "耐用", "结实", "坏", "破损", "裂", "瑕疵"),
    "物流": ("物流", "快递", "发货", "配送", "到货", "慢", "拖"),
    "售后": ("客服", "售后", "回复", "退货", "退款", "解决"),
    "价格": ("价格", "贵", "便宜", "性价比", "划算", "不值"),
    "包装": ("包装", "盒子", "泡沫", "纸箱"),
}

CLAUSE_SPLIT_RE = re.compile(r"[，。！？；,!?;]+")


class AspectExtractor:
    """方面抽取器：短句级情感 → 方面级聚合。"""

    def __init__(self, analyzer: SentimentAnalyzer | None = None):
        self.analyzer = analyzer or SentimentAnalyzer()

    @staticmethod
    def match_aspects(clause: str) -> list[str]:
        """返回一个短句命中的全部方面（一条短句可命中多个方面）。"""
        return [
            aspect for aspect, keywords in ASPECT_KEYWORDS.items()
            if any(word in clause for word in keywords)
        ]

    def extract(self, review: Review) -> dict[str, list[tuple[float, str]]]:
        """单条评论的方面情感明细：方面 -> [(情感分, 短句), ...]。"""
        found: dict[str, list[tuple[float, str]]] = {}
        for clause in CLAUSE_SPLIT_RE.split(review.text):
            clause = clause.strip()
            if not clause:
                continue
            score = self.analyzer.analyze(clause).score
            for aspect in self.match_aspects(clause):
                found.setdefault(aspect, []).append((score, clause))
        return found

    def analyze_all(self, reviews: list[Review]) -> dict[str, AspectSentiment]:
        """跨评论聚合，按提及数降序返回各 AspectSentiment。"""
        details: dict[str, list[tuple[float, str]]] = {}
        for review in reviews:
            for aspect, items in self.extract(review).items():
                details.setdefault(aspect, []).extend(items)

        result: dict[str, AspectSentiment] = {}
        for aspect, items in details.items():
            avg = round(sum(score for score, _ in items) / len(items), 2)
            label = "正面" if avg > 0.3 else "负面" if avg < -0.3 else "中性"
            # 负面方面展示最负面例句，正面/中性方面展示最正面例句
            ordered = sorted(
                items, key=lambda x: x[0] if label == "负面" else -x[0]
            )
            examples = [text[:24] for _, text in ordered[:2]]
            result[aspect] = AspectSentiment(aspect, len(items), avg, label, examples)
        return dict(
            sorted(result.items(), key=lambda kv: -kv[1].mentions)
        )
