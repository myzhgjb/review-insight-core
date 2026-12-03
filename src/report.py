"""洞察报告：概览 / 情感分布 / 方面情感 / 主题聚类 / 差评预警 / 高频痛点。"""

from __future__ import annotations

from .models import AspectSentiment, SentimentResult, TopicCluster, TrendAlert
from .store import ReviewStore


class InsightReport:
    """把各分析器结果汇总成一份可读报告。"""

    def __init__(self, title: str = "商品评论洞察与差评预警报告"):
        self.title = title

    def render(
        self,
        store: ReviewStore,
        sentiments: dict[str, SentimentResult],
        distribution: dict[str, int],
        aspects: dict[str, AspectSentiment],
        clusters: list[TopicCluster],
        alert: TrendAlert,
    ) -> str:
        stats = store.stats()
        total = max(1, stats["count"])
        lines: list[str] = []
        lines.append("=" * 66)
        lines.append(
            f"  {self.title}  |  {stats['count']} 条评论  |  参考日 {store.latest_date}"
        )
        lines.append("=" * 66)

        lines.append("")
        lines.append("[概览]")
        lines.append(
            f"  平均评分 {stats['avg_rating']:.2f} | 差评(≤2星) {stats['negative_count']} 条 "
            f"({stats['negative_rate']:.1%}) | 平均有用数 {stats['avg_helpful']:.2f}"
        )

        lines.append("")
        lines.append("[情感分布]（词典法，含否定词与程度副词）")
        lines.append(
            "  正面 {p} 条 ({pp:.1%}) | 负面 {n} 条 ({np:.1%}) | 中性 {m} 条 ({mp:.1%})".format(
                p=distribution.get("正面", 0), pp=distribution.get("正面", 0) / total,
                n=distribution.get("负面", 0), np=distribution.get("负面", 0) / total,
                m=distribution.get("中性", 0), mp=distribution.get("中性", 0) / total,
            )
        )
        sample = next(
            ((r, sentiments[r.review_id]) for r in store.reviews
             if sentiments[r.review_id].label == "负面"),
            None,
        )
        if sample:
            review, sent = sample
            lines.append(f"  示例 [{review.review_id}] {review.text[:30]} → {sent.label} ({sent.score})")

        lines.append("")
        lines.append("[方面情感]")
        lines.append("  方面     提及   均分   倾向   典型短句")
        for aspect in aspects.values():
            example = aspect.examples[0] if aspect.examples else "-"
            lines.append(
                f"  {aspect.aspect:<7} {aspect.mentions:>4}  {aspect.score:>6.2f}  "
                f"{aspect.label:<5}  {example}"
            )

        lines.append("")
        lines.append("[主题聚类]（关键词共现）")
        if not clusters:
            lines.append("  未发现满足阈值的主题簇")
        for index, cluster in enumerate(clusters[:5], start=1):
            lines.append(
                f"  {index}. {cluster.name:<24} 覆盖 {cluster.size} 条, "
                f"差评率 {cluster.negative_rate:.1%}"
            )

        lines.append("")
        lines.append("[差评趋势预警]")
        lines.append(f"  {alert.message}")
        advice = {
            "高危": "建议立即成立专项组，优先处理高频痛点并主动联系差评用户",
            "关注": "建议持续监控，排查近期差评集中的方面",
            "正常": "差评率稳定，保持现有监控频率即可",
        }
        lines.append(f"  处置建议: {advice[alert.level]}")

        negative_aspects = [a for a in aspects.values() if a.label == "负面"]
        lines.append("")
        lines.append("[高频痛点 TOP3]")
        for index, aspect in enumerate(negative_aspects[:3], start=1):
            lines.append(
                f"  {index}. {aspect.aspect}（提及 {aspect.mentions} 次, 均分 {aspect.score}）"
            )
        if not negative_aspects:
            lines.append("  暂无明显痛点")

        lines.append("")
        lines.append(
            f"[结论] 当前整体情感倾向: "
            f"{'偏负面' if distribution.get('负面', 0) > distribution.get('正面', 0) else '偏正面'},"
            f" 差评预警等级: {alert.level}。"
        )
        lines.append("=" * 66)
        return "\n".join(lines)

    def to_dict(
        self,
        store: ReviewStore,
        sentiments: dict[str, SentimentResult],
        distribution: dict[str, int],
        aspects: dict[str, AspectSentiment],
        clusters: list[TopicCluster],
        alert: TrendAlert,
    ) -> dict:
        return {
            "title": self.title,
            "stats": store.stats(),
            "distribution": distribution,
            "sentiments": {k: v.to_dict() for k, v in sentiments.items()},
            "aspects": {k: v.to_dict() for k, v in aspects.items()},
            "clusters": [c.to_dict() for c in clusters],
            "alert": alert.to_dict(),
        }
