"""评论存储与基础统计：按星级、时间窗口筛选，计算差评率。"""

from __future__ import annotations

from datetime import date, timedelta

from .models import Review


class ReviewStore:
    """内存评论库；时间窗口默认以库内最新日期为参考日，保证离线可复现。"""

    def __init__(self, reviews: list[Review] | None = None):
        self.reviews: list[Review] = []
        if reviews:
            self.add_many(reviews)

    def add(self, review: Review) -> None:
        if any(item.review_id == review.review_id for item in self.reviews):
            raise ValueError(f"评论 ID 重复: {review.review_id}")
        self.reviews.append(review)

    def add_many(self, reviews: list[Review]) -> None:
        for review in reviews:
            self.add(review)

    @property
    def latest_date(self) -> date | None:
        if not self.reviews:
            return None
        return max(item.as_date for item in self.reviews)

    def by_rating(self, max_rating: int) -> list[Review]:
        """返回评分不高于 max_rating 的评论。"""
        return [item for item in self.reviews if item.rating <= max_rating]

    def in_window(
        self, days: int, reference: str | date | None = None
    ) -> list[Review]:
        """参考日往前 days 天（含参考日）的评论。"""
        if days <= 0:
            raise ValueError("时间窗口天数必须为正")
        ref = self._resolve_reference(reference)
        if ref is None:
            return []
        start = ref - timedelta(days=days - 1)
        return [item for item in self.reviews if start <= item.as_date <= ref]

    def previous_window(
        self, days: int, reference: str | date | None = None
    ) -> list[Review]:
        """紧邻的上一个 days 天窗口。"""
        if days <= 0:
            raise ValueError("时间窗口天数必须为正")
        ref = self._resolve_reference(reference)
        if ref is None:
            return []
        end = ref - timedelta(days=days)
        start = end - timedelta(days=days - 1)
        return [item for item in self.reviews if start <= item.as_date <= end]

    def _resolve_reference(
        self, reference: str | date | None
    ) -> date | None:
        if reference is None:
            return self.latest_date
        return date.fromisoformat(reference) if isinstance(reference, str) else reference

    @staticmethod
    def negative_rate(reviews: list[Review]) -> float:
        """差评率 = 1~2 星评论数 / 总评论数。"""
        if not reviews:
            return 0.0
        return sum(1 for item in reviews if item.is_negative) / len(reviews)

    def stats(self) -> dict:
        """全库概览统计。"""
        if not self.reviews:
            return {"count": 0, "avg_rating": 0.0, "negative_count": 0,
                    "negative_rate": 0.0, "avg_helpful": 0.0}
        count = len(self.reviews)
        negatives = sum(1 for item in self.reviews if item.is_negative)
        return {
            "count": count,
            "avg_rating": round(sum(item.rating for item in self.reviews) / count, 2),
            "negative_count": negatives,
            "negative_rate": round(negatives / count, 4),
            "avg_helpful": round(sum(item.helpful for item in self.reviews) / count, 2),
        }
