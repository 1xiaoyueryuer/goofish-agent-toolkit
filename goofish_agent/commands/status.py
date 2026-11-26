# -*- coding: utf-8 -*-
"""goofish_agent.commands.status — 看当前登录态。"""
from __future__ import annotations

import argparse

from ..adapters.paths import DEFAULT_CDP_PORT
from ..application.status_service import run_status
from ..contracts.results import CommandResult


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--port", type=int, default=DEFAULT_CDP_PORT,
                        help="CDP 端口（默认 %d）" % DEFAULT_CDP_PORT)


def run(args: argparse.Namespace) -> CommandResult:
    return run_status(port=int(getattr(args, "port", DEFAULT_CDP_PORT)))


__all__ = ["add_arguments", "run"]
