"""goofish_agent.application.doctor_service — 环境体检。

只做只读检查，不启动浏览器、不建 run。
智能体的正确用法：先 doctor，按 next_action 修，再干正事。
"""
from __future__ import annotations

import sys

from ..adapters import browser, paths
from ..adapters.cdp import login_state
from ..contracts import ErrorCode, error, ok


def run_doctor(port: int, skip_browser: bool = False):
    checks: list[dict] = []

    def add(name: str, passed: bool, detail: str, hint: str = "") -> None:
        checks.append({"name": name, "ok": passed, "detail": detail,
                       **({"hint": hint} if hint and not passed else {})})

    # 1) Python
    ver = "%d.%d.%d" % sys.version_info[:3]
    add("python", sys.version_info >= (3, 10), ver,
        hint="需要 Python 3.10+")

    # 2) websockets
    try:
        import websockets  # noqa: F401
        add("websockets", True, "已安装")
    except Exception:
        add("websockets", False, "缺失", hint="pip install websockets")

    # 3) 浏览器
    exe = browser.find_browser()
    add("browser", bool(exe), exe or "未找到 Chrome / Edge",
        hint="安装 Chrome，或用 GOOFISH_BROWSER_PATH 指定可执行文件")

    # 4) 目录可写
    try:
        d = paths.ensure_dir(paths.state_dir())
        probe = d / ".write-probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        add("state_dir", True, str(d))
    except Exception as exc:
        add("state_dir", False, "%s (%s)" % (paths.state_dir(), exc),
            hint="检查目录权限，或用 GOOFISH_STATE_DIR 换一个可写目录")

    try:
        o = paths.ensure_dir(paths.output_root())
        probe = o / ".write-probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        add("output_dir", True, str(o))
    except Exception as exc:
        add("output_dir", False, "%s (%s)" % (paths.output_root(), exc),
            hint="用 GOOFISH_OUTPUT_DIR 换一个可写目录")

    if skip_browser:
        return ok(status="checked", data={"checks": checks, "port": port,
                                          "browser_checked": False})

    # 5) CDP 端口
    alive = browser.port_alive(port)
    add("cdp_port", alive, "127.0.0.1:%d %s" % (port, "在监听" if alive else "没开"),
        hint="跑 `goofish-agent login` 启动专用浏览器")

    # 6) 登录态
    if alive:
        try:
            st = login_state(port)
            add("login", st["valid"],
                "cookie %d 条 / unb=%s / token=%s"
                % (st["cookie_count"], st["has_unb"], st["has_token"]),
                hint="在浏览器窗口里扫码登录，或跑 `goofish-agent login`")
        except Exception as exc:
            add("login", False, "读取失败: %s" % exc,
                hint="浏览器可能刚启动，稍后重试")
    else:
        add("login", False, "未检查（端口没开）",
            hint="跑 `goofish-agent login` 启动专用浏览器")

    all_ready = all(c["ok"] for c in checks if c["name"] in
                    ("python", "websockets", "browser", "state_dir", "output_dir", "cdp_port", "login"))
    next_action = None if all_ready else _first_hint(checks)

    notes: list[str] = []
    if paths.is_fallback_output():
        notes.append(
            "输出目录已回退到 %s（桌面不可写，常见于受限环境）。"
            "想固定位置就设 GOOFISH_OUTPUT_DIR。" % paths.output_root()
        )

    return ok(status="ready" if all_ready else "needs_setup",
              data={"checks": checks, "port": port, "ready": all_ready,
                    "output_root": str(paths.output_root()),
                    "state_dir": str(paths.state_dir()),
                    **({"notes": notes} if notes else {})},
              next_action=next_action)


def _first_hint(checks: list[dict]) -> str | None:
    for c in checks:
        if not c["ok"] and c.get("hint"):
            return c["hint"]
    return None


__all__ = ["run_doctor"]
