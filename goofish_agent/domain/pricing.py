"""goofish_agent.domain.pricing — 价格分布与"这个品类值不值得做"的判读。

这是把实采结论固化成代码的部分：
同一套判读规则，换关键词也能复用，而且结论可解释（每条都带 reason）。

判读区间来自 2026-11-26 实采 300 条（10 关键词 × 30 条）：
    简历优化    中位 12 元  ≥100 元占比 0%
    面试辅导    中位 45 元  ≥100 元占比 10%
    BOSS直聘    中位 30 元  ≥100 元占比 10%
    猎头        中位 66 元  ≥100 元占比 50%
    招聘自动化  中位  2 元  ≥100 元占比 0%
    人才报告    中位  4 元  ≥100 元占比 0%
"""
from __future__ import annotations

import re
from statistics import median
from typing import Iterable, Optional

# 判读阈值（想调就改这里，别散落在业务代码里）
THRESH_TRIVIAL_MEDIAN = 10.0      # 中位价低于这个 → 白菜价市场
THRESH_PRICEABLE_MIN = 25.0       # 可定价区间下界（实测 BOSS直聘 中位 29.9，留余量）
THRESH_PRICEABLE_MAX = 99.0       # 可定价区间上界
THRESH_HIGH_SHARE = 0.30          # ≥100 元商品占比超过这个 → 存在高价裂缝
THRESH_WANT_WEAK = 5.0            # 想要中位数低于这个 → 需求弱

VERDICT_LABELS = {
    "no_purchase_power": "没有购买力：这个品类在闲鱼只值几块钱，别按它定价",
    "priceable": "可定价区间：这里有真实成交，可以直接对标",
    "high_price_gap": "存在高价裂缝：低价和高价并存，值得做差异化",
    "low_ticket": "低价引流区间：能做量，但撑不起客单价",
    "weak_demand": "需求偏弱：价格还行但没人要，先在标题/选品上找原因",
}


def quantile(sorted_values: list[float], q: float) -> Optional[float]:
    """线性插值分位数；输入必须已排序。"""
    if not sorted_values:
        return None
    if len(sorted_values) == 1:
        return sorted_values[0]
    pos = (len(sorted_values) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(sorted_values) - 1)
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (pos - lo)


def _prices(rows: Iterable[dict]) -> list[float]:
    out = []
    for row in rows:
        price = row.get("price")
        if isinstance(price, (int, float)) and price > 0:
            out.append(float(price))
    return sorted(out)


def _wants(rows: Iterable[dict]) -> list[float]:
    out = []
    for row in rows:
        want = row.get("want")
        if isinstance(want, (int, float)) and want >= 0:
            out.append(float(want))
    return sorted(out)


def summarize(rows: list[dict]) -> dict:
    """一组商品的分布摘要。空数据也能安全返回（n=0）。"""
    prices = _prices(rows)
    wants = _wants(rows)
    n = len(prices)
    if not n:
        return {
            "n": 0, "n_priced": 0, "p25": None, "median": None, "p75": None,
            "p90": None, "max": None, "ge100_share": None, "ge300_share": None,
            "want_median": None, "want_max": None,
        }
    return {
        "n": len(rows),
        "n_priced": n,
        "p25": round(quantile(prices, 0.25), 1),
        "median": round(median(prices), 1),
        "p75": round(quantile(prices, 0.75), 1),
        "p90": round(quantile(prices, 0.90), 1),
        "max": round(prices[-1], 1),
        "ge100_share": round(sum(1 for p in prices if p >= 100) / n, 3),
        "ge300_share": round(sum(1 for p in prices if p >= 300) / n, 3),
        "want_median": round(median(wants), 1) if wants else None,
        "want_max": round(wants[-1], 1) if wants else None,
    }


def verdict(summary: dict) -> dict:
    """把分布翻译成一句可执行的判断 + 理由。"""
    med = summary.get("median")
    if med is None:
        return {"label": "no_data", "text": "没有解析到价格，检查抓取结果", "reason": []}

    ge100 = summary.get("ge100_share") or 0.0
    want_med = summary.get("want_median")
    reasons = ["中位价 %.0f 元" % med, "≥100 元占比 %.0f%%" % (ge100 * 100)]
    if want_med is not None:
        reasons.append("想要中位数 %.0f" % want_med)

    if ge100 > THRESH_HIGH_SHARE:
        label = "high_price_gap"
    elif THRESH_PRICEABLE_MIN <= med <= THRESH_PRICEABLE_MAX:
        label = "priceable"
    elif med < THRESH_TRIVIAL_MEDIAN:
        label = "no_purchase_power"
    else:
        label = "low_ticket"

    # 需求弱优先报：价格再好没人要也没用
    if want_med is not None and want_med < THRESH_WANT_WEAK:
        label = "weak_demand"

    return {
        "label": label,
        "text": VERDICT_LABELS.get(label, ""),
        "reason": reasons,
    }


_TOKEN_EN = re.compile(r"[A-Za-z]{2,}|\d{2,}")
_TOKEN_CN = re.compile(r"[\u4e00-\u9fff]{2,}")


def title_tokens(title: str) -> set[str]:
    """粗分词：英文/数字整词 + 中文 2 字滑窗。够做高频词统计，不引依赖。"""
    tokens: set[str] = set()
    for run in _TOKEN_EN.findall(title or ""):
        tokens.add(run.lower())
    for run in _TOKEN_CN.findall(title or ""):
        for i in range(len(run) - 1):
            tokens.add(run[i:i + 2])
    return tokens


def top_tokens(rows: list[dict], limit: int = 10) -> list[tuple[str, int]]:
    freq: dict[str, int] = {}
    for row in rows:
        for tok in title_tokens(str(row.get("title") or "")):
            freq[tok] = freq.get(tok, 0) + 1
    return sorted(freq.items(), key=lambda kv: -kv[1])[:limit]


def top_by_want(rows: list[dict], limit: int = 5) -> list[dict]:
    """想要数最高的商品 —— 这是"什么形态卖得动"的最强信号。"""
    have = [r for r in rows if isinstance(r.get("want"), (int, float))]
    return sorted(have, key=lambda r: -r["want"])[:limit]


__all__ = [
    "quantile", "summarize", "verdict", "title_tokens", "top_tokens",
    "top_by_want", "VERDICT_LABELS",
]
