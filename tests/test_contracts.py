"""契约层：JSON 形状与退出码。智能体靠这个分流，改动等于改协议。"""
from __future__ import annotations

from goofish_agent.contracts import ErrorCode, ExitCode, error, ok


def test_ok_payload_shape():
    payload = ok(status="collected", run_id="gf-1", data={"n": 3},
                 next_action="goofish-agent analyze").to_dict("search")
    assert payload["ok"] is True
    assert payload["command"] == "search"
    assert payload["status"] == "collected"
    assert payload["run_id"] == "gf-1"
    assert payload["data"] == {"n": 3}
    assert payload["next_action"] == "goofish-agent analyze"
    assert "error" not in payload


def test_ok_omits_empty_optional_fields():
    payload = ok(status="checked").to_dict("doctor")
    assert "data" not in payload and "next_action" not in payload and "run_id" not in payload


def test_error_payload_shape_and_exit_code():
    res = error(code=ErrorCode.LOGIN_REQUIRED, message="未登录",
                next_action="goofish-agent login")
    payload = res.to_dict("search")
    assert payload["ok"] is False
    assert payload["error"]["code"] == "LOGIN_REQUIRED"
    assert payload["error"]["next_action"] == "goofish-agent login"
    assert res.exit_code == ExitCode.LOGIN_REQUIRED == 32


def test_exit_codes_are_distinct_for_agent_branching():
    codes = {
        "cdp": ErrorCode.CDP_NOT_RUNNING,
        "login": ErrorCode.LOGIN_REQUIRED,
        "timeout": ErrorCode.LOGIN_TIMEOUT,
        "scrape": ErrorCode.SCRAPE_FAILED,
        "run": ErrorCode.RUN_NOT_FOUND,
        "nodata": ErrorCode.NO_DATA,
    }
    exits = {error(code=c, message="x").exit_code for c in codes.values()}
    assert len(exits) == len(codes)


def test_error_without_next_action_is_valid():
    payload = error(code=ErrorCode.INTERNAL, message="boom").to_dict("analyze")
    assert "next_action" not in payload["error"]
