"""goofish_agent.adapters.goofish — 闲鱼页面 / 接口 / 字段映射的**唯一事实来源**。

这一节是本项目最贵的部分：全部来自 2026-11-26 的实采验证，不是猜的。

硬结论（改动前请先读）：
  1. 官方没有开放 API。所有数据只能从网页自身发出的 mtop 接口里拿。
  2. 搜索接口名：`mtop.taobao.idlemtopsearch.pc.search`
     ⚠️ 还有一个 `...search.shade` 变体，返回的是"推荐词/壳数据"，
        `resultList` 恒为空。抓错这个会看起来"成功但没有商品"。
  3. 商品字段路径：
        data.resultList[i].data.item.main.exContent.detailParams.title
        data.resultList[i].data.item.main.exContent.detailParams.soldPrice
        data.resultList[i].data.item.main.exContent.detailParams.itemId
        data.resultList[i].data.item.main.exContent.detailParams.userNick
        data.resultList[i].data.item.main.exContent.area
        data.resultList[i].data.item.main.clickParam.args.{publishTime,tbCatId,item_id}
  4. "N人想要"不在 wantNum 里！`clickParam.args.wantNum` 常年是 "0"（不可信），
     真实数字藏在标签文案里：
        exContent.fishTags.r3.tagList[].data.content  →  "2167人想要"
     必须从文案里正则提取，别用 wantNum。
  5. soldPrice 是字符串（"19.99"），不是数字；可能是 "".  ★
"""
from __future__ import annotations

import re
from typing import Any, Optional

SEARCH_API = "mtop.taobao.idlemtopsearch.pc.search"
SEARCH_API_SHADE = "mtop.taobao.idlemtopsearch.pc.search.shade"

LOGIN_URL = "https://www.goofish.com/login"
SEARCH_URL = "https://www.goofish.com/search?q={query}"
ITEM_URL = "https://www.goofish.com/item?id={item_id}"

_WANT_RE = re.compile(r"(\d[\d,]*)\s*人想要")
_NUM_RE = re.compile(r"(\d+(?:\.\d+)?)")


def _to_price(value: Any) -> Optional[float]:
    """soldPrice 形如 '19.99' / '' / 19.99；统一成 float 或 None。"""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value) if value > 0 else None
    if isinstance(value, str):
        text = value.replace(",", "").strip()
        if not text:
            return None
        m = _NUM_RE.search(text)
        if not m:
            return None
        try:
            num = float(m.group(1))
        except ValueError:
            return None
        return num if num > 0 else None
    return None


def _to_want(excontent: dict) -> Optional[int]:
    """从标签文案里取"N人想要"。取不到返回 None（不要回退到 wantNum）。"""
    tags = (((excontent.get("fishTags") or {}).get("r3") or {}).get("tagList")) or []
    for tag in tags:
        content = str(((tag or {}).get("data") or {}).get("content") or "")
        m = _WANT_RE.search(content)
        if m:
            try:
                return int(m.group(1).replace(",", ""))
            except ValueError:
                continue
    return None


def _to_tags(excontent: dict) -> list[str]:
    """把所有标签文案拉平（'回复超快' / '包邮' / '累计降价47%' 之类）。"""
    out: list[str] = []
    for group in (excontent.get("fishTags") or {}).values():
        for tag in (group or {}).get("tagList") or []:
            content = str(((tag or {}).get("data") or {}).get("content") or "").strip()
            if content and content not in out:
                out.append(content)
    return out


def parse_item(node: dict) -> Optional[dict]:
    """把 resultList 里的一条商品解析成扁平 dict；结构不符返回 None。"""
    try:
        main = node["data"]["item"]["main"]
    except (KeyError, TypeError):
        return None
    if not isinstance(main, dict):
        return None

    ex = main.get("exContent") or {}
    dp = ex.get("detailParams") or {}
    args = (main.get("clickParam") or {}).get("args") or {}

    item_id = str(dp.get("itemId") or args.get("item_id") or "")
    if not item_id:
        return None

    title = str(dp.get("title") or "").replace("\n", " ").strip()
    price = _to_price(dp.get("soldPrice")) or _to_price(args.get("price"))

    return {
        "item_id": item_id,
        "title": title,
        "price": price,
        "want": _to_want(ex),
        "area": str(ex.get("area") or ""),
        "nick": str(dp.get("userNick") or ""),
        "publish_time": str(args.get("publishTime") or ""),
        "category_id": str(args.get("tbCatId") or ""),
        "tags": _to_tags(ex),
    }


def parse_search_payload(payload: dict) -> list[dict]:
    """从一条 mtop 响应里抽出商品列表。

    只处理真搜索接口；`.shade` 变体直接跳过（它的 resultList 是空的）。
    """
    api = str(payload.get("api") or "")
    if api and api != SEARCH_API:
        return []
    data = payload.get("data")
    if not isinstance(data, dict):
        return []
    rows = data.get("resultList") or []
    out: list[dict] = []
    for node in rows:
        row = parse_item(node)
        if row:
            out.append(row)
    return out


def merge_items(batches: list[list[dict]]) -> list[dict]:
    """按 item_id 去重合并（翻页会重复下发同一批商品）。"""
    seen: set[str] = set()
    merged: list[dict] = []
    for batch in batches:
        for row in batch or []:
            iid = row.get("item_id")
            if not iid or iid in seen:
                continue
            seen.add(iid)
            merged.append(row)
    return merged


def has_next_page(payload: dict) -> Optional[bool]:
    """翻页信号：data.resultInfo.hasNextPage。"""
    data = payload.get("data") or {}
    info = data.get("resultInfo") or {}
    val = info.get("hasNextPage")
    return val if isinstance(val, bool) else None


__all__ = [
    "SEARCH_API", "SEARCH_API_SHADE", "LOGIN_URL", "SEARCH_URL", "ITEM_URL",
    "parse_item", "parse_search_payload", "merge_items", "has_next_page",
]
