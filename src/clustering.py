"""关键词共现聚类：用并查集把 frequently 同现的词合并成主题簇。

步骤：抽取领域关键词 → 过滤低频词 → 统计词对共现次数 →
共现达阈值的词合并到同一簇 → 统计每簇覆盖的评论与差评率。
"""

from __future__ import annotations

from collections import Counter, defaultdict
from itertools import combinations

from .models import Review, TopicCluster

DOMAIN_KEYWORDS = (
    "质量", "做工", "材质", "耐用", "结实", "破损", "裂", "瑕疵", "坏",
    "物流", "快递", "发货", "配送", "到货", "慢", "拖",
    "客服", "售后", "回复", "退货", "退款", "解决",
    "价格", "贵", "便宜", "划算", "性价比", "不值",
    "包装", "盒子", "泡沫", "纸箱",
    "满意", "喜欢", "推荐", "失望", "麻烦",
)


class TopicClusterer:
    """基于关键词共现的简单主题聚类器。"""

    def __init__(self, min_df: int = 2, min_cooccurrence: int = 2):
        if min_df < 1 or min_cooccurrence < 1:
            raise ValueError("min_df 与 min_cooccurrence 必须为正整数")
        self.min_df = min_df
        self.min_cooccurrence = min_cooccurrence

    @staticmethod
    def keywords_of(review: Review) -> set[str]:
        """一条评论命中的领域关键词集合。"""
        text = review.text.lower()
        return {word for word in DOMAIN_KEYWORDS if word in text}

    def cluster(self, reviews: list[Review]) -> list[TopicCluster]:
        """返回按覆盖评论数降序排列的主题簇。"""
        if not reviews:
            return []
        docs = [self.keywords_of(review) for review in reviews]
        df = Counter(word for doc in docs for word in doc)
        vocab = [word for word, count in df.items() if count >= self.min_df]
        if not vocab:
            return []

        parent = {word: word for word in vocab}

        def find(word: str) -> str:
            while parent[word] != word:
                parent[word] = parent[parent[word]]
                word = parent[word]
            return word

        def union(a: str, b: str) -> None:
            root_a, root_b = find(a), find(b)
            if root_a != root_b:
                parent[root_a] = root_b

        cooccurrence: Counter[tuple[str, str]] = Counter()
        for doc in docs:
            present = sorted(word for word in doc if word in parent)
            for a, b in combinations(present, 2):
                cooccurrence[(a, b)] += 1
        for (a, b), count in cooccurrence.items():
            if count >= self.min_cooccurrence:
                union(a, b)

        groups: dict[str, list[str]] = defaultdict(list)
        for word in vocab:
            groups[find(word)].append(word)

        # 多词簇优先；高频但孤立的词（df>=3）也单独成簇，避免遗漏重要主题
        clusters: list[TopicCluster] = []
        used: set[str] = set()
        ordered_groups = sorted(
            groups.values(), key=lambda words: (-len(words), -max(df[w] for w in words))
        )
        for words in ordered_groups:
            words = sorted(words, key=lambda w: -df[w])
            if len(words) == 1 and df[words[0]] < 3:
                continue
            keys = set(words)
            members = [
                review for review, doc in zip(reviews, docs) if doc & keys
            ]
            if not members:
                continue
            negative_rate = round(
                sum(1 for item in members if item.is_negative) / len(members), 4
            )
            clusters.append(
                TopicCluster(
                    keywords=words,
                    review_ids=[item.review_id for item in members],
                    size=len(members),
                    negative_rate=negative_rate,
                )
            )
            used.update(words)

        clusters.sort(key=lambda c: (-c.size, c.name))
        return clusters
