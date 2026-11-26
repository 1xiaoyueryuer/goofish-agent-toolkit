"""CLI 层：参数解析 + 结构化输出 + 退出码（不连浏览器）。"""
from __future__ import annotations

import json

import pytest

from goofish_agent import cli


def test_search_requires_keywords():
    with pytest.raises(SystemExit) as exc:
        cli.build_parser().parse_args(["search"])
    assert exc.value.code == 2


def test_search_parses_multiple_keywords():
    ns = cli.build_parser().parse_args(["search", "简历优化", "BOSS直聘", "--limit", "10"])
    assert ns.command == "search"
    assert ns.keywords == ["简历优化", "BOSS直聘"]
    assert ns.limit == 10


def test_unknown_command_exits_2():
    with pytest.raises(SystemExit) as exc:
        cli.build_parser().parse_args(["nope"])
    assert exc.value.code == 2


def test_doctor_skip_browser_returns_zero(isolated_env, capsys):
    rc = cli.main(["doctor", "--skip-browser"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert payload["ok"] is True
    assert payload["command"] == "doctor"
    names = {c["name"] for c in payload["data"]["checks"]}
    assert "state_dir" in names and "output_dir" in names


def test_search_without_browser_fails_with_actionable_error(isolated_env, capsys):
    """端口 1 上肯定没有 CDP —— 必须给出 CDP_NOT_RUNNING + 可执行的 next_action。"""
    rc = cli.main(["search", "x", "--port", "1", "--dry-run"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 30
    assert payload["error"]["code"] == "CDP_NOT_RUNNING"
    assert payload["error"]["next_action"] == "goofish-agent login"


def test_analyze_without_any_run(isolated_env, capsys):
    rc = cli.main(["analyze"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 35
    assert payload["error"]["code"] == "RUN_NOT_FOUND"


def test_runs_empty(isolated_env, capsys):
    rc = cli.main(["runs"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert payload["data"]["count"] == 0
    assert payload["next_action"].startswith("goofish-agent search")
