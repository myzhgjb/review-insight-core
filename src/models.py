"""数据模型层：评论、情感结果、方面情感、主题簇与趋势预警。

所有分析器都只依赖这些结构，方便把真实平台评论接进来。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date


@dataclass
class Review:
    """一条商品评论。"""

    review_id: str
    text: str
    rating: int          # 1~5 星
    date: str            # ISO 日期，如 2026-11-30
    helpful: int = 0     # 有用数

    def __post_init__(self) -> None:
        if not self.review_id or not self.text:
            raise ValueError("评论 ID 和文本不能为空")
        if not 1 <= self.rating <= 5:
            raise ValueError("评分必须在 1~5 之间")
        if self.helpful < 0:
            raise ValueError("有用数不能为负")
        date.fromisoformat(self.date)  # 格式非法时直接抛错

    @property
    def as_date(self) -> date:
        return date.fromisoformat(self.date)

    @property
    def is_negative(self) -> bool:
        """差评口径：1~2 星。"""
        return self.rating <= 2


@dataclass
class SentimentResult:
    """词典法情感分析结果。"""

    label: str                              # 正面 / 负面 / 中性
    score: float                            # 累计情感分，正为正面
    hits: list[tuple[str, float]] = field(default_factory=list)  # (词, 分值)

    def to_dict(self) -> dict:
        return {"label": self.label, "score": self.score, "hits": self.hits}


@dataclass
class AspectSentiment:
    """某个方面（质量/物流/售后/价格/包装）的聚合情感。"""

    aspect: str
    mentions: int
    score: float
    label: str
    examples: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "aspect": self.aspect,
            "mentions": self.mentions,
            "score": self.score,
            "label": self.label,
            "examples": list(self.examples),
        }


@dataclass
class TopicCluster:
    """关键词共现形成的一个主题簇。"""

    keywords: list[str]
    review_ids: list[str]
    size: int
    negative_rate: float

    @property
    def name(self) -> str:
        return "/".join(self.keywords[:4])

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "keywords": list(self.keywords),
            "review_ids": list(self.review_ids),
            "size": self.size,
            "negative_rate": self.negative_rate,
        }


@dataclass
class TrendAlert:
    """差评趋势预警结果。"""

    level: str               # 正常 / 关注 / 高危
    recent_rate: float
    recent_count: int
    recent_total: int
    prior_rate: float
    prior_count: int
    prior_total: int
    delta: float
    message: str

    def to_dict(self) -> dict:
        return {
            "level": self.level,
            "recent_rate": self.recent_rate,
            "prior_rate": self.prior_rate,
            "delta": self.delta,
            "message": self.message,
        }
