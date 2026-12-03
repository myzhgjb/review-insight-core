"""review-insight-core 单元测试：存储、情感、方面、聚类、预警与报告。

运行：python -m unittest discover -s tests -v
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.aspects import AspectExtractor  # noqa: E402
from src.cli import build_insight, sample_reviews  # noqa: E402
from src.clustering import TopicClusterer  # noqa: E402
from src.models import Review  # noqa: E402
from src.report import InsightReport  # noqa: E402
from src.sentiment import SentimentAnalyzer  # noqa: E402
from src.store import ReviewStore  # noqa: E402
from src.trend import TrendDetector  # noqa: E402


class TestReview(unittest.TestCase):
    def test_negative_flag_and_date(self):
        review = Review("R", "质量很差", 2, "2026-11-30", 5)
        self.assertTrue(review.is_negative)
        self.assertEqual(review.as_date.isoformat(), "2026-11-30")

    def test_validation(self):
        with self.assertRaises(ValueError):
            Review("R", "文本", 6, "2026-11-30")
        with self.assertRaises(ValueError):
            Review("R", "文本", 3, "not-a-date")


class TestReviewStore(unittest.TestCase):
    def setUp(self):
        self.reviews = sample_reviews()
        self.store = ReviewStore(self.reviews)

    def test_stats(self):
        stats = self.store.stats()
        self.assertEqual(stats["count"], 14)
        self.assertEqual(stats["negative_count"], 6)
        self.assertAlmostEqual(stats["avg_rating"], 3.14)

    def test_windows(self):
        self.assertEqual(len(self.store.in_window(7)), 8)
        self.assertEqual(len(self.store.previous_window(7)), 6)
        self.assertEqual(len(self.store.in_window(7, "2026-11-20")), 3)

    def test_by_rating_and_rate(self):
        self.assertEqual(len(self.store.by_rating(2)), 6)
        self.assertAlmostEqual(ReviewStore.negative_rate(self.store.by_rating(2)), 1.0)
        self.assertEqual(ReviewStore.negative_rate([]), 0.0)

    def test_duplicate_id_and_bad_window(self):
        with self.assertRaises(ValueError):
            self.store.add(self.reviews[0])
        with self.assertRaises(ValueError):
            self.store.in_window(0)


class TestSentimentAnalyzer(unittest.TestCase):
    def setUp(self):
        self.analyzer = SentimentAnalyzer()

    def test_positive_and_negative(self):
        self.assertEqual(self.analyzer.analyze("质量很好，推荐购买").label, "正面")
        self.assertEqual(self.analyzer.analyze("非常失望，太差了").label, "负面")

    def test_negation(self):
        self.assertEqual(self.analyzer.analyze("不好用").label, "负面")
        self.assertEqual(self.analyzer.analyze("没有破损").label, "正面")
        neg = self.analyzer.analyze("不好用")
        self.assertLess(neg.score, 0)

    def test_degree_adverbs(self):
        base = self.analyzer.analyze("好").score
        strong = self.analyzer.analyze("非常好").score
        weak = self.analyzer.analyze("稍微好").score
        self.assertGreater(strong, base)
        self.assertLess(weak, base)

    def test_not_confuse_feichang_with_negation(self):
        """「非常」里的「非」不能当成否定词。"""
        result = self.analyzer.analyze("非常差")
        self.assertEqual(result.label, "负面")
        self.assertLess(result.score, -1)

    def test_distribution(self):
        results = [
            self.analyzer.analyze("很好"),
            self.analyzer.analyze("很差"),
            self.analyzer.analyze("good"),
        ]
        counts = SentimentAnalyzer.distribution(results)
        self.assertEqual(counts["正面"], 1)
        self.assertEqual(counts["负面"], 1)
        self.assertEqual(counts["中性"], 1)


class TestAspectExtractor(unittest.TestCase):
    def setUp(self):
        self.reviews = sample_reviews()
        self.extractor = AspectExtractor()

    def test_multi_aspect(self):
        single = self.extractor.extract(self.reviews[0])
        self.assertIn("质量", single)
        self.assertIn("物流", single)
        self.assertIn("包装", single)

    def test_aspect_aggregation(self):
        aspects = self.extractor.analyze_all(self.reviews)
        self.assertEqual(aspects["物流"].label, "负面")
        self.assertEqual(aspects["包装"].label, "正面")
        self.assertGreater(aspects["质量"].mentions, 5)
        self.assertTrue(all(a.examples for a in aspects.values()))


class TestTopicClusterer(unittest.TestCase):
    def test_clusters(self):
        clusters = TopicClusterer().cluster(sample_reviews())
        self.assertGreaterEqual(len(clusters), 3)
        names = [cluster.name for cluster in clusters]
        self.assertTrue(any("物流" in name for name in names))
        self.assertTrue(all(cluster.size >= 3 for cluster in clusters))
        self.assertEqual(clusters, sorted(clusters, key=lambda c: (-c.size, c.name)))

    def test_empty_and_invalid(self):
        self.assertEqual(TopicClusterer().cluster([]), [])
        with self.assertRaises(ValueError):
            TopicClusterer(min_df=0)


class TestTrendDetector(unittest.TestCase):
    def test_high_alert(self):
        alert = TrendDetector().detect(ReviewStore(sample_reviews()))
        self.assertEqual(alert.level, "高危")
        self.assertAlmostEqual(alert.recent_rate, 0.75)
        self.assertEqual(alert.prior_rate, 0.0)
        self.assertEqual(alert.recent_total, 8)

    def test_normal_when_stable(self):
        good = [
            Review("G1", "质量很好", 5, "2026-11-25"),
            Review("G2", "物流很快", 5, "2026-11-28"),
            Review("G3", "价格划算", 4, "2026-11-19"),
            Review("G4", "包装精美", 5, "2026-11-21"),
        ]
        alert = TrendDetector().detect(ReviewStore(good))
        self.assertEqual(alert.level, "正常")
        self.assertEqual(alert.recent_rate, 0.0)

    def test_reference_override(self):
        alert = TrendDetector().detect(
            ReviewStore(sample_reviews()), reference="2026-11-20"
        )
        self.assertEqual(alert.recent_total, 3)
        self.assertEqual(alert.prior_total, 0)

    def test_invalid_params(self):
        with self.assertRaises(ValueError):
            TrendDetector(window_days=0)


class TestInsightReport(unittest.TestCase):
    def setUp(self):
        self.data = build_insight(sample_reviews())

    def test_render_sections(self):
        store, sentiments, distribution, aspects, clusters, alert, report = self.data
        text = report.render(store, sentiments, distribution, aspects, clusters, alert)
        for token in ["商品评论洞察与差评预警报告", "情感分布", "方面情感",
                      "主题聚类", "差评趋势预警", "高频痛点", "高危"]:
            self.assertIn(token, text)

    def test_to_dict(self):
        store, sentiments, distribution, aspects, clusters, alert, report = self.data
        data = report.to_dict(store, sentiments, distribution, aspects, clusters, alert)
        self.assertEqual(data["stats"]["count"], 14)
        self.assertEqual(len(data["sentiments"]), 14)
        self.assertEqual(data["alert"]["level"], "高危")
        self.assertGreater(len(data["clusters"]), 0)


if __name__ == "__main__":
    unittest.main()
