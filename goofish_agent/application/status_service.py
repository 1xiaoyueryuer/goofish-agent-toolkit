"""goofish_agent.application.status_service — 当前登录态 / 浏览器 / 输出目录。"""
from __future__ import annotations

from ..adapters import browser, paths
from ..adapters.cdp import account_nick, login_state
from ..contracts import ok


def run_status(port: int):
    alive = browser.port_alive(port)
    data: dict = {
        "port": port,
        "cdp_alive": alive,
        "profile_dir": str(paths.profile_dir()),
        "state_dir": str(paths.state_dir()),
        "output_root": str(paths.output_root()),
        "logged_in": False,
        "runs": len(paths.list_runs()),
    }

    if alive:
        try:
            st = login_state(port)
            data.update({
                "logged_in": st["valid"],
                "cookie_count": st["cookie_count"],
                "cookie_domains": st["domains"],
            })
            if st["valid"]:
                nick = account_nick(port)
                if nick:
                    data["nick"] = nick
        except Exception as exc:
            data["error"] = "读取登录态失败: %s" % exc
    else:
        data["hint"] = "浏览器没启动，跑 `goofish-agent login`"

    next_action = None
    if not alive:
        next_action = "goofish-agent login"
    elif not data.get("logged_in"):
        next_action = "在浏览器窗口里扫码登录，然后重跑 `goofish-agent status`"

    return ok(status="logged_in" if data.get("logged_in") else "not_logged_in",
              data=data, next_action=next_action)


__all__ = ["run_status"]
