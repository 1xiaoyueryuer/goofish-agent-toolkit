# -*- coding: utf-8 -*-
"""goofish_agent.commands.doctor — 环境体检。

    goofish-agent doctor
    goofish-agent doctor --skip-browser
"""
from __future__ import annotations

import argparse

from ..adapters.paths import DEFAULT_CDP_PORT
from ..application.doctor_service import run_doctor
from ..contracts.results import CommandResult


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--port", type=int, default=DEFAULT_CDP_PORT,
                        help="CDP 端口（默认 %d）" % DEFAULT_CDP_PORT)
    parser.add_argument("--skip-browser", action="store_true",
                        help="只查本地环境，不连浏览器")


def run(args: argparse.Namespace) -> CommandResult:
    return run_doctor(port=int(getattr(args, "port", DEFAULT_CDP_PORT)),
                      skip_browser=bool(getattr(args, "skip_browser", False)))


__all__ = ["add_arguments", "run"]
