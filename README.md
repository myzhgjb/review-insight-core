# review-insight-core — 商品评论洞察与差评预警（核心功能精简实现）

> 用 Python 标准库实现评论洞察内核：**词典情感分析 / 方面级情感 / 关键词共现聚类 / 差评趋势预警 / 洞察报告**。零第三方依赖，开箱即跑。

本项目是「GitHub 简历贡献」电商系列项目之一，分析思路借鉴 **Sorftime MCP Skill** 的评论洞察工作流与电商 VOC（Voice of Customer）分析方法。不追求复刻商业 VOC 平台的完整能力，而是把「从评论里找出会损害转化的痛点」这条链路抽出来，做成一个人人能读懂、能运行、能改的完整实现。

## 一、它解决什么问题

| 评论运营痛点 | 本项目的解法 |
| --- | --- |
| 看不出评论整体情绪 | `SentimentAnalyzer` 纯词典法打分，含否定词与程度副词 |
| 只知道「差评多」不知道差在哪 | `AspectExtractor` 把情感落到质量/物流/售后/价格/包装五个方面 |
| 评论太多看不出主题 | `TopicClusterer` 用关键词共现 + 并查集自动聚成主题簇 |
| 差评恶化发现太晚 | `TrendDetector` 比较近 7 天与上一 7 天的差评率，输出预警等级 |
| 报告缺少行动指向 | `InsightReport` 汇总高频痛点与处置建议 |

## 二、核心架构

```
  评论 Review (文本/星级/时间/有用数)
        │
        ▼
   ReviewStore ── 按星级 / 时间窗口筛选 + 差评率统计
        │
   ┌────┴────────┬─────────────┬──────────────┐
   ▼             ▼             ▼              ▼
SentimentAnalyzer AspectExtractor TopicClusterer TrendDetector
最长匹配词典      短句→方面聚合   关键词共现并查集  近7天 vs 前7天
否定词取反        五方面情感      词频/共现阈值     差评率环比
程度副词加权                                    正常/关注/高危
   └────┬────────┴─────────────┴──────────────┘
        ▼
   InsightReport → 文本报告 / JSON
```

关键设计：

- **否定与程度要一起处理**：先剔除上下文里的程度副词再判断否定词，避免「非常」中的「非」被误判为否定（这是词典法的经典坑）。
- **方面级而非全文级**：按标点切短句，先判短句情感再归属方面，一条评论可同时命中多个方面。
- **聚类只用并查集**：关键词共现达到阈值就合并，纯标准库实现，无需 sklearn。
- **参考日默认取库内最新日期**：离线数据也能稳定复现趋势结论，不必依赖系统当前时间。

## 三、目录结构

```
review-insight/
├── src/
│   ├── __init__.py
│   ├── models.py      # Review / SentimentResult / AspectSentiment / TopicCluster / TrendAlert
│   ├── store.py       # ReviewStore 存储与时间窗口统计
│   ├── sentiment.py   # SentimentAnalyzer 词典情感（否定 + 程度）
│   ├── aspects.py     # AspectExtractor 方面级情感
│   ├── clustering.py  # TopicClusterer 关键词共现聚类
│   ├── trend.py       # TrendDetector 差评趋势预警
│   ├── report.py      # InsightReport 洞察报告
│   └── cli.py         # 命令行演示（14 条模拟评论）
├── tests/
│   ├── test_insight.py     # 21 项单元测试
│   └── make_screenshots.py # 截图生成脚本
├── screenshots/
│   ├── 01-cli-demo.png
│   └── 02-unit-tests.png
└── README.md
```

## 四、运行过程（本人实测，Windows + Python 3.13）

### 环境要求

仅 Python 3.8+，无需 pip 安装任何包。生成截图时才需要 Pillow（可选）。

### 步骤 1：运行评论洞察演示

```bash
cd review-insight
python -m src.cli demo
```

实际输出见截图 `screenshots/01-cli-demo.png`：

![CLI 评论洞察演示](screenshots/01-cli-demo.png)

演示依次验证六件事：

1. **灌入评论**：14 条模拟评论，平均评分 3.14，差评 6 条（42.9%）
2. **情感分析**：`非常好` 得分高于 `好`，`不好用` 被取反为负面，`非常差` 不会被「非」误判
3. **方面情感**：物流（-0.75）与价格（-0.42）为负面，包装（+0.62）为正面
4. **主题聚类**：得到「物流/慢」「质量」「价格」等 5 个主题簇
5. **趋势预警**：近 7 天差评率 75.0%（6/8），上一窗口 0.0%（0/6），等级 **高危**
6. **洞察报告**：输出概览、情感分布、方面情感、聚类、预警与高频痛点

### 步骤 2：运行单元测试

```bash
python -m unittest discover -s tests -v
```

实际输出见截图 `screenshots/02-unit-tests.png`：

![单元测试](screenshots/02-unit-tests.png)

21 项测试覆盖评论校验、时间窗口、词典情感与否定词、程度副词、方面抽取、共现聚类、趋势预警、报告结构，全部通过。

### 步骤 3：导出结构化结果（可选）

```bash
python -m src.cli json
```

实测返回包含 `stats`、`distribution`、`sentiments`（逐条命中词明细）、`aspects`、`clusters`、`alert` 的 JSON，可直接接入运营看板。

### 步骤 4：重新生成截图（可选）

```bash
pip install pillow
"C:/Users/mayuzhou/.workbuddy/binaries/python/envs/default/Scripts/python.exe" tests/make_screenshots.py
```

脚本用微软雅黑字体渲染真实命令输出，生成两张 PNG。

## 五、接真实评论数据

把 `src/cli.py` 里的 `sample_reviews()` 换成平台评论即可：

```python
from src.models import Review

reviews = [
    Review(
        review_id=item["id"],
        text=item["content"],
        rating=item["rating"],
        date=item["created_at"][:10],  # ISO 日期
        helpful=item.get("helpful", 0),
    )
    for item in platform_reviews
]
```

> 真实场景的情感词典需要按类目扩充；本项目保留的是与平台无关的分析骨架。

## 六、和原版 VOC 工具的差距

这是教学向精简实现，刻意省略了：预训练语言模型情感分类、多语言支持、表情与图片理解、评论去重与刷评识别、自动生成回复、可视化看板。保留的是最核心的设计思想——**把评论拆成情感、方面、主题、趋势四层可解释信号，并把恶化趋势变成可行动的预警**。源码约 600 行有效代码，适合作为理解评论洞察类项目的入口。

## 七、许可

MIT — 可自由使用、修改、商用。
