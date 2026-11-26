"""goofish_agent.adapters.cdp — 极简 CDP 客户端（只依赖 websockets）。

职责：
  * 连上浏览器/标签页的 devtools websocket；
  * 发命令、收结果、把事件丢进队列（供抓包用）；
  * 提供 cookie 读取（Storage.getCookies，浏览器级）与页面操作（标签页级）。

特意没有做成通用库：只保留本项目要用的 5 个方法，少一点抽象少一点坑。
"""
from __future__ import annotations

import asyncio
import json
import urllib.request
from typing import Any, Optional

import websockets

_LOGIN_FIELDS = ("unb", "_m_h5_tk")


class CdpError(RuntimeError):
    """CDP 调用失败（连不上 / 命令报错 / 超时）。"""


def _browser_ws(port: int, timeout: float = 3.0) -> str:
    with urllib.request.urlopen("http://127.0.0.1:%d/json/version" % port,
                                timeout=timeout) as resp:
        return json.load(resp)["webSocketDebuggerUrl"]


def _page_ws(port: int, timeout: float = 3.0) -> Optional[str]:
    with urllib.request.urlopen("http://127.0.0.1:%d/json/list" % port,
                                timeout=timeout) as resp:
        targets = json.load(resp)
    pages = [t for t in targets if t.get("type") == "page" and t.get("webSocketDebuggerUrl")]
    return pages[0]["webSocketDebuggerUrl"] if pages else None


class CdpSession:
    """一个 CDP 连接。用法：

        async with CdpSession.page(9222) as cdp:
            await cdp.navigate("https://www.goofish.com/search?q=xxx")
    """

    def __init__(self, ws_url: str):
        self._ws_url = ws_url
        self._ws = None
        self._id = 0
        self._pending: dict[int, asyncio.Future] = {}
        self._reader: Optional[asyncio.Task] = None
        self.events: asyncio.Queue = asyncio.Queue()

    # ---------- 构造 ----------
    @classmethod
    async def browser(cls, port: int) -> "CdpSession":
        return cls(_browser_ws(port))

    @classmethod
    async def page(cls, port: int) -> "CdpSession":
        url = _page_ws(port)
        if not url:
            raise CdpError("CDP 里没有可用标签页（浏览器可能刚启动还没加载完）")
        return cls(url)

    async def __aenter__(self) -> "CdpSession":
        self._ws = await websockets.connect(self._ws_url, max_size=128 * 1024 * 1024)
        self._reader = asyncio.create_task(self._read_loop())
        return self

    async def __aexit__(self, *exc) -> None:
        if self._reader:
            self._reader.cancel()
        if self._ws:
            await self._ws.close()

    # ---------- 协议 ----------
    async def _read_loop(self) -> None:
        async for raw in self._ws:
            msg = json.loads(raw)
            mid = msg.get("id")
            if mid is not None and mid in self._pending:
                fut = self._pending.pop(mid)
                if not fut.done():
                    fut.set_result(msg)
            else:
                await self.events.put(msg)

    async def send(self, method: str, params: Optional[dict] = None,
                   timeout: float = 20.0) -> dict:
        if not self._ws:
            raise CdpError("连接尚未建立")
        self._id += 1
        mid = self._id
        fut = asyncio.get_event_loop().create_future()
        self._pending[mid] = fut
        await self._ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        try:
            msg = await asyncio.wait_for(fut, timeout=timeout)
        except asyncio.TimeoutError as exc:
            raise CdpError("CDP 命令超时: %s" % method) from exc
        if "error" in msg:
            raise CdpError("CDP 报错 %s: %s" % (method, msg["error"]))
        return msg.get("result", {})

    async def evaluate(self, expression: str, timeout: float = 20.0) -> Any:
        res = await self.send("Runtime.evaluate", {
            "expression": expression,
            "returnByValue": True,
            "awaitPromise": True,
        }, timeout=timeout)
        return (res.get("result") or {}).get("value")

    async def navigate(self, url: str, wait_seconds: float = 3.0) -> None:
        await self.send("Page.navigate", {"url": url})
        await asyncio.sleep(wait_seconds)

    async def cookies(self) -> list[dict]:
        res = await self.send("Storage.getCookies", {})
        return res.get("cookies", [])

    # ---------- 便捷 ----------
    async def pump(self, seconds: float, on_body) -> None:
        """消费事件若干秒，把抓到的响应体回调出去。

        on_body(request_id, url) 由调用方实现（要不要取 body、怎么解析）。
        """
        deadline = asyncio.get_event_loop().time() + seconds
        while True:
            left = deadline - asyncio.get_event_loop().time()
            if left <= 0:
                return
            try:
                msg = await asyncio.wait_for(self.events.get(), timeout=left)
            except asyncio.TimeoutError:
                return
            await on_body(msg)


def _is_login_cookie(c: dict) -> bool:
    return c.get("name") in _LOGIN_FIELDS and bool(c.get("value"))


def login_state(port: int) -> dict:
    """同步读取登录态（给 status / doctor / search 前置检查用）。

    只认 unb + _m_h5_tk 同时存在 —— 实测游客态也会下发 _m_h5_tk，
    但不会有 unb，只判断其中一个会误判成"已登录"。
    """
    async def _run() -> dict:
        async with await CdpSession.browser(port) as cdp:
            cookies = await cdp.cookies()
        hit = [c for c in cookies if "goofish" in (c.get("domain") or "")]
        names = {c["name"] for c in hit if c.get("value")}
        return {
            "cookie_count": len(hit),
            "has_unb": "unb" in names,
            "has_token": "_m_h5_tk" in names,
            "valid": all(f in names for f in _LOGIN_FIELDS),
            "domains": sorted({c.get("domain", "") for c in hit}),
        }

    return asyncio.run(_run())


def account_nick(port: int) -> Optional[str]:
    """从 cookie 里取 tracknick（闲鱼昵称），拿不到返回 None。

    注意：不返回 unb 原值，只返回是否存在的布尔值，避免把用户 ID 写进日志。
    """
    async def _run() -> Optional[str]:
        async with await CdpSession.browser(port) as cdp:
            cookies = await cdp.cookies()
        for c in cookies:
            if c.get("name") == "tracknick" and c.get("value"):
                return str(c["value"])
        return None

    return asyncio.run(_run())


def open_login_page(port: int, url: str) -> bool:
    """把现有标签页导航到登录页。返回是否成功。

    为什么需要它：浏览器开着但登录态失效（unb 丢了）时，页面可能还停在
    搜索结果上，用户看不到登录入口。此时必须先把页面送到登录页，再等扫码。
    """
    async def _run() -> bool:
        async with await CdpSession.page(port) as cdp:
            await cdp.send("Page.enable")
            await cdp.navigate(url, wait_seconds=2.0)
        return True

    try:
        return asyncio.run(_run())
    except Exception:
        return False


def current_url(port: int) -> Optional[str]:
    """读当前标签页 URL（排障用）。"""
    async def _run() -> Optional[str]:
        async with await CdpSession.page(port) as cdp:
            return await cdp.evaluate("location.href")

    try:
        return asyncio.run(_run())
    except Exception:
        return None


__all__ = ["CdpError", "CdpSession", "login_state", "account_nick",
           "open_login_page", "current_url"]
