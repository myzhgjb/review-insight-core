"""差评趋势预警：近 N 天差评率 vs 上一个 N 天窗口。

参考日默认取评论库中的最新日期，因此离线数据也能得到稳定结论。
"""

from __future__ import annotations

from datetime import date

from .models import TrendAlert
from .store import ReviewStore


class TrendDetector:
    """差评率环比检测器。"""

    def __init__(
        self, window_days: int = 7, alert_rate: float = 0.20, rise_ratio: float = 1.5
    ):
        if window_days <= 0 or alert_rate <= 0 or rise_ratio <= 0:
            raise ValueError("窗口天数、预警阈值、环比倍数必须为正")
        self.window_days = window_days
        self.alert_rate = alert_rate
        self.rise_ratio = rise_ratio

    def detect(
        self, store: ReviewStore, reference: str | date | None = None
    ) -> TrendAlert:
        """比较最近窗口与上一窗口的差评率，给出预警等级。"""
        recent = store.in_window(self.window_days, reference)
        prior = store.previous_window(self.window_days, reference)
        recent_rate = store.negative_rate(recent)
        prior_rate = store.negative_rate(prior)
        delta = round(recent_rate - prior_rate, 4)

        if prior_rate > 0:
            relative = recent_rate / prior_rate
        else:
            relative = float("inf") if recent_rate > 0 else 1.0

        high = recent_rate >= self.alert_rate and relative >= self.rise_ratio
        medium = recent_rate >= self.alert_rate or relative >= self.rise_ratio
        level = "高危" if high else "关注" if medium else "正常"

        ratio_text = "新增" if prior_rate == 0 else f"{relative:.1f}倍"
        message = (
            f"近 {self.window_days} 天差评率 {recent_rate:.1%} "
            f"({sum(r.is_negative for r in recent)}/{len(recent)})，"
            f"上一窗口 {prior_rate:.1%} "
            f"({sum(r.is_negative for r in prior)}/{len(prior)})，"
            f"环比 {ratio_text}，预警等级 {level}"
        )
        return TrendAlert(
            level=level,
            recent_rate=round(recent_rate, 4),
            recent_count=sum(r.is_negative for r in recent),
            recent_total=len(recent),
            prior_rate=round(prior_rate, 4),
            prior_count=sum(r.is_negative for r in prior),
            prior_total=len(prior),
            delta=delta,
            message=message,
        )
