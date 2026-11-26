"""goofish_agent.application.search_service — 跑一次行情采集。

编排：
    前置检查（端口 / 登录） → 建 run → 逐关键词抓 → 落盘 → 汇总

风控策略（别删）：
  * 关键词之间默认停 4 秒；这是"人翻页"的节奏，不是机器扫站。
  * 每个关键词默认只抓 1 页（30 条），足够算分位；抓多了既慢又容易触发验证。
  * 一旦某关键词 0 条，不重试 —— 重试是最容易把账号推给风控的动作。
"""
from __future__ import annotations

import time

from ..adapters import browser, paths
from ..adapters.cdp import login_state
from ..adapters.scraper import scrape_keyword
from ..contracts import ErrorCode, error, ok
from . import run_service


def run_search(keywords: list[str], *, port: int, pages: int = 1,
               limit: int = 30, sleep_sec: float = 4.0, settle: float = 8.0,
               dry_run: bool = False):
    kws = [k.strip() for k in keywords if k and k.strip()]
    if not kws:
        return error(code=ErrorCode.USAGE, message="至少给一个关键词",
                     next_action='goofish-agent search "简历优化"')

    # --- 前置检查 ---
    if not browser.port_alive(port):
        return error(
            code=ErrorCode.CDP_NOT_RUNNING,
            message="CDP 端口 %d 没有监听，浏览器没启动。" % port,
            next_action="goofish-agent login",
        )
    try:
        st = login_state(port)
    except Exception as exc:
        return error(code=ErrorCode.CDP_CONNECT_FAILED,
                     message="连上端口但读不到登录态: %s" % exc,
                     next_action="goofish-agent status")
    if not st["valid"]:
        return error(
            code=ErrorCode.LOGIN_REQUIRED,
            message="未登录（cookie 里缺 unb 或 _m_h5_tk）",
            data={"cookie_count": st["cookie_count"]},
            next_action="在浏览器窗口里扫码登录，或 `goofish-agent login`",
        )

    if dry_run:
        return ok(status="planned",
                  data={"keywords": kws, "pages": pages, "limit": limit,
                        "sleep_sec": sleep_sec, "port": port,
                        "estimated_seconds": int(len(kws) * (settle + 8 + sleep_sec))},
                  message="dry-run：只检查了登录态，没有抓取",
                  next_action="去掉 --dry-run 再跑一次")

    # --- 建 run ---
    meta = run_service.create(kws, pages=pages, limit=limit)
    run_id = meta["run_id"]
    run_service.update(run_id, status="running")
    run_service.log(run_id, "run_started", keywords=kws, pages=pages, limit=limit)

    per_keyword: dict[str, dict] = {}
    total = 0

    for idx, kw in enumerate(kws):
        if idx:
            time.sleep(sleep_sec)
        started = time.time()
        try:
            items, sc_meta = scrape_keyword(port, kw, pages=pages, settle=settle)
        except Exception as exc:
            per_keyword[kw] = {"n": 0, "priced": 0, "error": "%s: %s" % (type(exc).__name__, exc)}
            run_service.log(run_id, "keyword_failed", keyword=kw, error=str(exc))
            continue

        items = items[:limit] if limit else items
        priced = sum(1 for r in items if r.get("price"))
        run_service.write_items(run_id, kw, items)
        run_service.log(run_id, "keyword_done", keyword=kw, n=len(items),
                        priced=priced, responses=sc_meta.get("responses"),
                        seconds=round(time.time() - started, 1))
        per_keyword[kw] = {
            "n": len(items),
            "priced": priced,
            "responses": sc_meta.get("responses"),
        }
        total += len(items)

    # --- 收尾 ---
    if total == 0:
        run_service.update(run_id, status="empty", results=per_keyword)
        return error(
            code=ErrorCode.NO_DATA,
            message="所有关键词都抓到 0 条商品。常见原因：页面结构变了 / 被风控 / 登录态失效。",
            run_id=run_id,
            data={"keywords": per_keyword},
            next_action="先跑 `goofish-agent status` 确认登录态，再重试单个关键词",
        )

    run_service.update(run_id, status="collected", results=per_keyword)
    run_service.log(run_id, "run_collected", total=total)

    return ok(
        status="collected",
        run_id=run_id,
        data={
            "keywords": per_keyword,
            "total_items": total,
            "pages_per_keyword": pages,
            "out_dir": str(paths.run_dir(run_id)),
            "output_root": str(paths.output_root()),
        },
        next_action="goofish-agent analyze --run-id %s" % run_id,
    )


__all__ = ["run_search"]
