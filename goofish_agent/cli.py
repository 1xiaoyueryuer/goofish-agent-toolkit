#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""goofish-agent CLI — 统一入口。

分层（与 boss-hr-agent-toolkit 同构）：
    cli.py         ← 注册 argparse + 调用 commands + emit JSON + 顶层退出码
    commands/      ← CLI 参数 → application 请求
    application/   ← 状态校验 + 业务编排
    adapters/      ← 浏览器 / CDP / 闲鱼接口字段映射
    domain/        ← 纯逻辑：价格分布与判读（无 IO）
    contracts/     ← 统一结果 / 退出码 / 错误对象

输出约定（给智能体用）：
    成功： {"ok": true,  "command": "...", "status": "...", "run_id": "...",
            "data": {...}, "next_action": "..."}
    失败： {"ok": false, "command": "...",
            "error": {"code": "...", "message": "...", "next_action": "..."}}
    stdout 只有 JSON；所有进度/诊断信息走 stderr。

用法：
    python -m goofish_agent doctor
    python -m goofish_agent login
    python -m goofish_agent search "简历优化" "BOSS直聘"
    python -m goofish_agent analyze
"""
from __future__ import annotations

import argparse
import json
import os
import sys

# Windows 控制台默认 GBK，中文 JSON 会 UnicodeEncodeError；
# 必须在任何输出之前把 stdout/stderr 切到 UTF-8。
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from goofish_agent import __version__  # noqa: E402
from goofish_agent.commands import (  # noqa: E402
    analyze as analyze_cmd,
    doctor as doctor_cmd,
    login as login_cmd,
    runs as runs_cmd,
    search as search_cmd,
    status as status_cmd,
)

COMMANDS = {
    "doctor": (doctor_cmd.add_arguments, doctor_cmd.run),
    "login": (login_cmd.add_arguments, login_cmd.run),
    "status": (status_cmd.add_arguments, status_cmd.run),
    "search": (search_cmd.add_arguments, search_cmd.run),
    "analyze": (analyze_cmd.add_arguments, analyze_cmd.run),
    "runs": (runs_cmd.add_arguments, runs_cmd.run),
}


def _emit(payload: dict, exit_code: int = 0) -> int:
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    sys.stdout.flush()
    return exit_code


def _log(msg: str) -> None:
    sys.stderr.write("[goofish-agent] %s\n" % msg)
    sys.stderr.flush()


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="goofish-agent",
        description="闲鱼行情采集与店铺运营工具包（skill + CLI）。",
    )
    p.add_argument("--version", action="version", version="goofish-agent %s" % __version__)
    sub = p.add_subparsers(dest="command", required=True)
    for name, (add_args, _run) in COMMANDS.items():
        cmd = sub.add_parser(name, help="%s 命令" % name)
        add_args(cmd)
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    add_args_fn, run_fn = COMMANDS[args.command]
    try:
        result = run_fn(args)
    except KeyboardInterrupt:
        _log("被用户中断")
        return _emit({"ok": False, "command": args.command,
                      "error": {"code": "INTERRUPTED", "message": "用户中断"}}, 130)
    except Exception as exc:  # 兜底：任何未捕获异常都要给出结构化 JSON
        _log("内部错误: %s: %s" % (type(exc).__name__, exc))
        return _emit({"ok": False, "command": args.command,
                      "error": {"code": "INTERNAL",
                                "message": "%s: %s" % (type(exc).__name__, exc)}}, 99)

    return _emit(result.to_dict(args.command), int(result.exit_code))


if __name__ == "__main__":
    sys.exit(main())
