# -*- coding: utf-8 -*-
"""goofish_agent.commands.search — 采集行情。

    goofish-agent search "简历优化" "BOSS直聘" --limit 30
    goofish-agent search "招聘" --pages 2 --dry-run
"""
from __future__ import annotations

import argparse

from ..adapters.paths import DEFAULT_CDP_PORT
from ..application.search_service import run_search
from ..contracts.results import CommandResult


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("keywords", nargs="+", help="一个或多个搜索关键词")
    parser.add_argument("--port", type=int, default=DEFAULT_CDP_PORT,
                        help="CDP 端口（默认 %d）" % DEFAULT_CDP_PORT)
    parser.add_argument("--pages", type=int, default=1,
                        help="每个关键词抓几页（默认 1 页 ≈ 30 条）")
    parser.add_argument("--limit", type=int, default=30,
                        help="每个关键词最多保留多少条（默认 30）")
    parser.add_argument("--sleep", type=float, default=4.0,
                        help="关键词之间的停顿秒数（默认 4，别调太小）")
    parser.add_argument("--settle", type=float, default=8.0,
                        help="页面打开后等接口响应落地的秒数（默认 8）")
    parser.add_argument("--dry-run", action="store_true",
                        help="只检查登录态和参数，不真的抓")


def run(args: argparse.Namespace) -> CommandResult:
    return run_search(
        list(getattr(args, "keywords", [])),
        port=int(getattr(args, "port", DEFAULT_CDP_PORT)),
        pages=int(getattr(args, "pages", 1)),
        limit=int(getattr(args, "limit", 30)),
        sleep_sec=float(getattr(args, "sleep", 4.0)),
        settle=float(getattr(args, "settle", 8.0)),
        dry_run=bool(getattr(args, "dry_run", False)),
    )


__all__ = ["add_arguments", "run"]
