# -*- coding: utf-8 -*-
"""goofish_agent.commands.analyze — 统计数据。

    goofish-agent analyze                       # 最近一个 run
    goofish-agent analyze --run-id gf-...
    goofish-agent analyze --input D:\\my-data     # 任意目录的商品 JSON
"""
from __future__ import annotations

import argparse

from ..application.analyze_service import run_analyze
from ..contracts.results import CommandResult


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--run-id", default=None,
                        help="指定 run（默认用最近一次采集）")
    parser.add_argument("--input", default=None,
                        help="直接分析一个目录里的 *.json 商品列表（不依赖 run）")


def run(args: argparse.Namespace) -> CommandResult:
    return run_analyze(run_id=getattr(args, "run_id", None),
                       input_dir=getattr(args, "input", None))


__all__ = ["add_arguments", "run"]
