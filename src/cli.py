"""CLI 演示入口：灌评论 → 情感/方面分析 → 聚类 → 趋势预警 → 洞察报告。

用法：
  python -m src.cli demo   # 完整演示（默认）
  python -m src.cli json   # 输出结构化 JSON
"""

from __future__ import annotations

import json
import sys

from .aspects import AspectExtractor
from .clustering import TopicClusterer
from .models import Review
from .report import InsightReport
from .sentiment import SentimentAnalyzer
from .store import ReviewStore
from .trend import TrendDetector


def sample_reviews() -> list[Review]:
    """14 条模拟评论：前一周口碑正常，近一周差评集中爆发。"""
    raw = [
        ("R01", "质量很好，做工精细，物流很快，包装也很精美", 5, "2026-11-18", 12),
        ("R02", "价格划算，性价比高，客服回复及时", 4, "2026-11-19", 5),
        ("R03", "包装严实，材质耐用，很满意", 5, "2026-11-20", 8),
        ("R04", "物流速度还可以，价格便宜", 4, "2026-11-21", 3),
        ("R05", "非常好用，结实耐用，推荐购买", 5, "2026-11-22", 7),
        ("R06", "售后态度不错，问题很快就解决了", 4, "2026-11-23", 2),
        ("R07", "质量很差，用了三天就坏了，非常失望", 2, "2026-11-24", 20),
        ("R08", "物流太慢了，发货拖了一周，快递还不送上门", 1, "2026-11-25", 15),
        ("R09", "包装破损，盒子压扁，里面的东西裂了", 2, "2026-11-26", 9),
        ("R10", "客服不回复，售后没人管，退货很麻烦", 1, "2026-11-27", 18),
        ("R11", "价格有点贵，不过质量还不错", 3, "2026-11-28", 4),
        ("R12", "又慢又贵，物流不靠谱，不值这个价", 2, "2026-11-29", 11),
        ("R13", "垃圾质量，非常差，强烈不推荐", 1, "2026-11-30", 22),
        ("R14", "虽然有瑕疵但整体不错，客服解决了问题", 5, "2026-11-30", 1),
    ]
    return [Review(*item) for item in raw]


def build_insight(reviews: list[Review]):
    """复用同一条分析流水线：存储 → 情感 → 方面 → 聚类 → 预警 → 报告。"""
    store = ReviewStore(reviews)
    analyzer = SentimentAnalyzer()
    sentiments = analyzer.analyze_reviews(reviews)
    distribution = analyzer.distribution(list(sentiments.values()))
    aspects = AspectExtractor(analyzer).analyze_all(reviews)
    clusters = TopicClusterer().cluster(reviews)
    alert = TrendDetector().detect(store)
    return store, sentiments, distribution, aspects, clusters, alert, InsightReport()


def demo() -> None:
    print("=" * 66)
    print("review-insight-core · 商品评论洞察与差评预警演示")
    print("=" * 66)

    reviews = sample_reviews()
    store, sentiments, distribution, aspects, clusters, alert, report = build_insight(reviews)

    print("\n[1] 灌入模拟评论")
    stats = store.stats()
    print(f"  共 {stats['count']} 条, 平均评分 {stats['avg_rating']:.2f}, "
          f"差评 {stats['negative_count']} 条 ({stats['negative_rate']:.1%})")
    print(f"  日期范围: {min(r.as_date for r in reviews)} ~ {store.latest_date}")

    print("\n[2] 情感分析（词典法 + 否定词 + 程度副词）")
    print(f"  分布: {distribution}")
    for review in reviews:
        if review.review_id in {"R07", "R11", "R13"}:
            sent = sentiments[review.review_id]
            hits = " ".join(f"{word}({value})" for word, value in sent.hits)
            print(f"  {review.review_id} {sent.label} {sent.score:5.2f} [{hits}]")

    print("\n[3] 方面情感（质量/物流/售后/价格/包装）")
    for aspect in aspects.values():
        print(f"  {aspect.aspect:<5} 提及 {aspect.mentions:>2} 次, 均分 {aspect.score:6.2f}, "
              f"倾向 {aspect.label}")

    print("\n[4] 关键词共现聚类")
    for cluster in clusters:
        print(f"  {cluster.name:<24} 覆盖 {cluster.size} 条, 差评率 {cluster.negative_rate:.1%}")

    print("\n[5] 差评趋势预警（近 7 天 vs 前 7 天）")
    print(f"  {alert.message}")

    print("\n[6] 洞察报告")
    print(report.render(store, sentiments, distribution, aspects, clusters, alert))


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "demo"
    if cmd == "demo":
        demo()
    elif cmd == "json":
        store, sentiments, distribution, aspects, clusters, alert, report = build_insight(
            sample_reviews()
        )
        print(json.dumps(
            report.to_dict(store, sentiments, distribution, aspects, clusters, alert),
            ensure_ascii=False,
            indent=2,
        ))
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
