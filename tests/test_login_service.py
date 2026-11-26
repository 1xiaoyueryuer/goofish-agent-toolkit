"""login 的行为矩阵（全部用 monkeypatch，不碰真实浏览器）。"""
from __future__ import annotations

import pytest

from goofish_agent.application import login_service


class Spy:
    def __init__(self, **kw):
        self.__dict__.update(kw)
        self.calls = []

    def __getattr__(self, name):
        raise AssertionError("未预期的调用: %s" % name)


@pytest.fixture()
def env(isolated_env, monkeypatch):
    """默认状态：浏览器已开、未登录、有 Chrome。"""
    monkeypatch.setattr(login_service.browser, "port_alive", lambda port: True)
    monkeypatch.setattr(login_service.browser, "find_browser", lambda: "C:/chrome.exe")
    monkeypatch.setattr(login_service, "login_state",
                        lambda port: {"valid": False, "cookie_count": 17})
    monkeypatch.setattr(login_service, "open_login_page", lambda port, url: True)
    return isolated_env


def test_already_logged_in_does_not_touch_browser(env, monkeypatch):
    monkeypatch.setattr(login_service, "login_state",
                        lambda port: {"valid": True, "cookie_count": 20})
    called = {"n": 0}

    def boom(*a, **k):
        called["n"] += 1
        raise AssertionError("已登录时不应该做任何浏览器操作")

    monkeypatch.setattr(login_service.browser, "launch", boom)
    monkeypatch.setattr(login_service, "open_login_page", boom)

    res = login_service.run_login(port=9222)
    assert res.ok and res.status == "already_logged_in"
    assert called["n"] == 0


def test_existing_browser_gets_navigated_to_login_page(env, monkeypatch):
    """回归：浏览器开着但登出时不会导航到登录页，用户就看不到二维码。"""
    seen = {}

    def fake_open(port, url):
        seen["url"] = url
        return True

    monkeypatch.setattr(login_service, "open_login_page", fake_open)
    monkeypatch.setattr(login_service.browser, "launch",
                        lambda *a, **k: pytest.fail("不该启动新浏览器"))

    res = login_service.run_login(port=9222, no_wait=True)
    assert res.ok and res.status == "browser_opened"
    assert res.data["login_page_opened"] is True
    assert res.data["launched"] is False
    assert seen["url"].endswith("/login")


def test_launches_browser_when_port_closed(env, monkeypatch):
    monkeypatch.setattr(login_service.browser, "port_alive", lambda port: False)
    monkeypatch.setattr(login_service.browser, "launch", lambda *a, **k: None)
    monkeypatch.setattr(login_service.browser, "wait_port", lambda port, timeout=25: True)

    res = login_service.run_login(port=9222, no_wait=True)
    assert res.ok
    assert res.data["launched"] is True
    assert res.data["login_page_opened"] is True


def test_launch_failure_is_actionable(env, monkeypatch):
    monkeypatch.setattr(login_service.browser, "port_alive", lambda port: False)

    def fail(*a, **k):
        raise OSError("拒绝访问")

    monkeypatch.setattr(login_service.browser, "launch", fail)
    res = login_service.run_login(port=9222, no_wait=True)
    assert not res.ok
    assert res.error.code.value == "BROWSER_LAUNCH_FAILED"
    assert res.exit_code == 31


def test_login_timeout_reports_retry_action(env, monkeypatch):
    monkeypatch.setattr(login_service, "wait_for_login", lambda port, timeout=180: None)
    res = login_service.run_login(port=9222, timeout=1)
    assert not res.ok
    assert res.error.code.value == "LOGIN_TIMEOUT"
    assert "扫码" in res.next_action
    assert "login" in res.next_action


def test_reset_refused_while_browser_running(env):
    res = login_service.run_login(port=9222, reset=True)
    assert not res.ok
    assert res.error.code.value == "CDP_PORT_BUSY"
