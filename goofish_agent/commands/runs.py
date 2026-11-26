# -*- coding: utf-8 -*-
"""goofish_agent.commands.runs — 列出历史采集任务。

    goofish-agent runs
    goofish-agent runs --limit 5
"""
from __future__ import annotations

import argparse

from ..adapters import paths
from ..application import run_service
from ..contracts.results import CommandResult, ok


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--limit", type=int, default=20,
                        help="最多列多少个（默认 20）")


def run(args: argparse.Namespace) -> CommandResult:
    limit = int(getattr(args, "limit", 20))
    rows = []
    for d in paths.list_runs()[:limit]:
        meta = run_service.load(d.name) or {}
        results = meta.get("results") or {}
        rows.append({
            "run_id": d.name,
            "created_at": meta.get("created_at"),
            "status": meta.get("status"),
            "keywords": meta.get("keywords") or [],
            "items": sum(int(v.get("n") or 0) for v in results.values()),
            "out_dir": str(d),
        })

    return ok(status="listed",
              data={"runs": rows, "count": len(rows),
                    "output_root": str(paths.output_root())},
              next_action=(None if rows else "goofish-agent search <关键词>"))


__all__ = ["add_arguments", "run"]
