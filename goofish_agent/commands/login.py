# -*- coding: utf-8 -*-
"""goofish_agent.commands.login — 启动专用浏览器并等扫码。

    goofish-agent login                 # 启动 + 等扫码（默认 180 秒）
    goofish-agent login --no-wait       # 只启动窗口，不阻塞
    goofish-agent login --reset         # 清掉 profile 重新来（浏览器需先关闭）
"""
from __future__ import annotations

import argparse

from ..adapters.paths import DEFAULT_CDP_PORT
from ..application.login_service import run_login
from ..contracts.results import CommandResult


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--port", type=int, default=DEFAULT_CDP_PORT,
                        help="CDP 端口（默认 %d）" % DEFAULT_CDP_PORT)
    parser.add_argument("--timeout", type=float, default=180.0,
                        help="等待扫码的秒数（默认 180）")
    parser.add_argument("--no-wait", action="store_true",
                        help="只打开窗口，不等登录完成")
    parser.add_argument("--reset", action="store_true",
                        help="删除专用浏览器 profile（必须先关掉浏览器）")
    parser.add_argument("--headless", action="store_true",
                        help="无头模式（不推荐：指纹更容易被风控）")


def run(args: argparse.Namespace) -> CommandResult:
    return run_login(
        port=int(getattr(args, "port", DEFAULT_CDP_PORT)),
        timeout=float(getattr(args, "timeout", 180.0)),
        no_wait=bool(getattr(args, "no_wait", False)),
        reset=bool(getattr(args, "reset", False)),
        headless=bool(getattr(args, "headless", False)),
    )


__all__ = ["add_arguments", "run"]
