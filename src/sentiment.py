"""纯词典法中文情感分析：否定词取反 + 程度副词加权。

不依赖 jieba / transformers：按最长匹配扫描词典，再回看前 3 个字符的上下文，
命中否定词（不/没/无…）则情感取反，命中程度副词（很/非常/稍微…）则缩放。
"""

from __future__ import annotations

from .models import Review, SentimentResult

POSITIVE_WORDS = {
    "很好": 2.0, "不错": 2.0, "喜欢": 2.0, "满意": 2.0, "推荐": 2.0,
    "划算": 2.0, "精美": 2.0, "耐用": 2.0, "结实": 2.0, "舒服": 2.0,
    "清晰": 1.5, "方便": 1.5, "便宜": 1.5, "及时": 1.5, "严实": 1.5,
    "靠谱": 1.5, "好": 1.0, "快": 1.0, "棒": 2.0, "解决": 1.0,
}

NEGATIVE_WORDS = {
    "很差": -2.0, "垃圾": -3.0, "失望": -2.0, "破损": -2.0, "难用": -2.0,
    "不值": -2.0, "坏了": -2.0, "坏": -2.0, "退货": -2.0, "麻烦": -1.5,
    "慢": -1.5, "贵": -1.5, "吵": -1.5, "卡": -1.5, "差": -1.5,
    "瑕疵": -1.0, "问题": -1.0, "拖": -1.0, "裂": -2.0,
}

NEGATIONS = ("没有", "没", "不", "无", "别", "非")
DEGREE_WORDS = {
    "非常": 2.0, "超级": 2.0, "特别": 1.8, "很": 1.5, "太": 1.5,
    "比较": 1.2, "有点": 0.7, "稍微": 0.6,
}


class SentimentAnalyzer:
    """词典情感分析器。"""

    def __init__(
        self,
        positive: dict[str, float] | None = None,
        negative: dict[str, float] | None = None,
        context_window: int = 3,
    ):
        self.lexicon = {**(positive or POSITIVE_WORDS), **(negative or NEGATIVE_WORDS)}
        self.context_window = context_window
        self._words = sorted(self.lexicon, key=len, reverse=True)
        self._degrees = sorted(DEGREE_WORDS.items(), key=lambda kv: -len(kv[0]))

    def analyze(self, text: str) -> SentimentResult:
        """扫描文本，返回情感标签、累计分和命中词明细。"""
        hits: list[tuple[str, float]] = []
        i = 0
        while i < len(text):
            matched = next((w for w in self._words if text.startswith(w, i)), None)
            if matched is None:
                i += 1
                continue
            context = text[max(0, i - self.context_window) : i]
            value = self.lexicon[matched]
            # 先把程度副词从上下文里剔除，避免「非常」中的「非」被误判为否定词
            clean_context = context
            for word, _ in self._degrees:
                clean_context = clean_context.replace(word, "")
            if any(neg in clean_context for neg in NEGATIONS):
                value = -value  # 否定词取反，如「不好」→ 负面
            degree = next(
                (factor for word, factor in self._degrees if word in context), 1.0
            )
            value *= degree
            hits.append((matched, round(value, 2)))
            i += len(matched)

        score = round(sum(value for _, value in hits), 2)
        if score > 0.5:
            label = "正面"
        elif score < -0.5:
            label = "负面"
        else:
            label = "中性"
        return SentimentResult(label, score, hits)

    def analyze_reviews(self, reviews: list[Review]) -> dict[str, SentimentResult]:
        """批量分析，返回 review_id -> 情感结果。"""
        return {review.review_id: self.analyze(review.text) for review in reviews}

    @staticmethod
    def distribution(results: list[SentimentResult]) -> dict[str, int]:
        """统计正面/负面/中性数量。"""
        counts = {"正面": 0, "负面": 0, "中性": 0}
        for result in results:
            counts[result.label] = counts.get(result.label, 0) + 1
        return counts
