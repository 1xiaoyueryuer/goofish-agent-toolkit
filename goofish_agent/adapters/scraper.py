"""goofish_agent.adapters.scraper — 用 CDP 抓一次搜索页的全部商品。

流程（实测可用，别随意改顺序）：
    enable(Page, Network) → navigate(搜索页) → 等接口响应落地
    → Network.getResponseBody 取 body → parse_search_payload
    → 滚到底触发下一页 → 重复

关键细节：
  * 一定要 `Page.enable` + `Network.enable`，否则收不到 Network 事件。
  * 判定"抓到响应"用 `Network.loadingFinished`（此时 body 已就绪），
    不要在 `responseReceived` 里直接取 body —— 会拿到空。
  * 事件必须由一个后台 reader 收进队列，主协程只做编排；
    否则 `send()` 等待结果时会把事件吃掉。
"""
from __future__ import annotations

import json
import time
from typing import Optional

from .cdp import CdpSession
from .goofish import SEARCH_API, SEARCH_URL, parse_search_payload


async def _collect(cdp: CdpSession, seconds: float, bodies: list[dict],
                   pending: dict[str, str]) -> None:
    """消费事件若干秒，把搜索接口的响应体收进 bodies。"""

    async def on_event(msg: dict) -> None:
        method = msg.get("method")
        if method == "Network.responseReceived":
            url = (msg.get("params") or {}).get("response", {}).get("url", "")
            if SEARCH_API in url and ".shade" not in url:
                pending[(msg["params"])["requestId"]] = url
        elif method == "Network.loadingFinished":
            rid = (msg.get("params") or {}).get("requestId")
            if rid and rid in pending:
                pending.pop(rid, None)
                try:
                    res = await cdp.send("Network.getResponseBody", {"requestId": rid})
                    body = res.get("body")
                    if body:
                        bodies.append(json.loads(body))
                except Exception:
                    # 单个响应体失败不该毁掉整次抓取
                    pass

    await cdp.pump(seconds, on_event)


def scrape_keyword(port: int, keyword: str, pages: int = 1,
                   settle: float = 8.0, per_scroll: float = 6.0,
                   scrolls_per_page: int = 4) -> tuple[list[dict], dict]:
    """抓一个关键词，返回 (items, meta)。同步入口，内部 asyncio.run。"""
    import asyncio

    async def _run() -> tuple[list[dict], dict]:
        bodies: list[dict] = []
        pending: dict[str, str] = {}
        scrolls = 0

        async with await CdpSession.page(port) as cdp:
            await cdp.send("Page.enable")
            await cdp.send("Network.enable")
            await cdp.navigate(SEARCH_URL.format(query=_q(keyword)), wait_seconds=settle)
            await _collect(cdp, settle, bodies, pending)

            captured = len(bodies)
            while captured < max(1, pages) and scrolls < max(1, pages) * scrolls_per_page:
                scrolls += 1
                await cdp.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                await _collect(cdp, per_scroll, bodies, pending)
                if len(bodies) > captured:
                    captured = len(bodies)

            url = await cdp.evaluate("location.href")

        batches = [parse_search_payload(b) for b in bodies]
        items = []
        seen: set[str] = set()
        for batch in batches:
            for row in batch:
                if row["item_id"] not in seen:
                    seen.add(row["item_id"])
                    items.append(row)

        meta = {
            "keyword": keyword,
            "responses": len(bodies),
            "scrolls": scrolls,
            "final_url": url,
        }
        return items, meta

    return asyncio.run(_run())


def _q(keyword: str) -> str:
    from urllib.parse import quote
    return quote(keyword)


def wait_for_login(port: int, timeout: float = 180.0, interval: float = 3.0) -> Optional[dict]:
    """等用户扫码完成。返回登录态 dict，超时返回 None。"""
    from .cdp import login_state

    deadline = time.time() + timeout
    last_count = -1
    while time.time() < deadline:
        try:
            st = login_state(port)
        except Exception:
            st = None
        if st:
            if st["cookie_count"] != last_count:
                last_count = st["cookie_count"]
            if st.get("valid"):
                return st
        time.sleep(interval)
    return None


__all__ = ["scrape_keyword", "wait_for_login"]
