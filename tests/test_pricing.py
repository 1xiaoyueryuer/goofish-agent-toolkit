"""判读规则：用本次调研的真实分布做回归，防止以后改阈值改出反直觉结论。"""
from __future__ import annotations

from goofish_agent.domain import pricing


def rows_with(prices, wants=None):
    wants = wants or [None] * len(prices)
    return [{"price": p, "want": w, "title": "简历优化 代写"} for p, w in zip(prices, wants)]


def test_quantile_interpolates():
    vals = [1.0, 2.0, 3.0, 4.0]
    assert pricing.quantile(vals, 0.0) == 1.0
    assert pricing.quantile(vals, 0.5) == 2.5
    assert pricing.quantile(vals, 1.0) == 4.0


def test_summarize_shape():
    s = pricing.summarize(rows_with([10, 20, 30], [5, 10, 15]))
    assert s["n"] == 3
    assert s["median"] == 20
    assert s["want_median"] == 10
    assert s["ge100_share"] == 0.0


def test_summarize_ignores_missing_price():
    s = pricing.summarize(rows_with([None, 0, 50]))
    assert s["n_priced"] == 1
    assert s["median"] == 50


def test_summarize_empty_is_safe():
    s = pricing.summarize([])
    assert s["n"] == 0 and s["median"] is None


def test_verdict_priceable_band():
    """BOSS直聘 实测中位 29.9 → 必须判为可定价区间。"""
    s = pricing.summarize(rows_with([25, 29.9, 39, 119], [40, 45, 50, 120]))
    assert pricing.verdict(s)["label"] == "priceable"


def test_verdict_no_purchase_power():
    """招聘自动化 实测中位 2 元、想要中位 24 → 无购买力（不是"没人要"，是"要的人只肯出 2 块"）。"""
    s = pricing.summarize(rows_with([1, 2, 2, 7], [10, 20, 24, 30]))
    assert pricing.verdict(s)["label"] == "no_purchase_power"


def test_verdict_high_price_gap():
    """猎头 ≥100 元占比 50% → 存在高价裂缝。"""
    s = pricing.summarize(rows_with([50, 66, 299, 1540, 1500, 1000], [3, 5, 8, 9, 10, 11]))
    assert pricing.verdict(s)["label"] == "high_price_gap"


def test_verdict_weak_demand_overrides_price():
    """人才报告：中位 4 元、想要中位 6 —— 价格本来就算白菜，但需求弱要优先报出来。"""
    s = pricing.summarize(rows_with([20, 25, 40], [1, 2, 3]))
    assert pricing.verdict(s)["label"] == "weak_demand"


def test_verdict_no_data():
    assert pricing.verdict(pricing.summarize([]))["label"] == "no_data"


def test_verdict_always_has_reason():
    s = pricing.summarize(rows_with([10, 20, 30], [5, 6, 7]))
    v = pricing.verdict(s)
    assert v["text"] and v["reason"]


def test_title_tokens_chinese_and_ascii():
    toks = pricing.title_tokens("BOSS直聘 简历优化 cv")
    assert "boss" in toks and "cv" in toks
    assert "简历" in toks and "优化" in toks


def test_top_by_want_orders_desc():
    rows = rows_with([1, 2, 3], [10, 300, 20])
    top = pricing.top_by_want(rows, 2)
    assert [r["want"] for r in top] == [300, 20]


def test_top_tokens_counts():
    rows = [{"title": "简历优化 简历代写"}, {"title": "简历优化 一对一"}]
    freq = dict(pricing.top_tokens(rows))
    assert freq["简历"] == 2
    assert freq["优化"] == 2
