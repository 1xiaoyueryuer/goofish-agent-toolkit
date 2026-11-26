"""goofish_agent.application.login_service — 建立登录会话。

设计要点（重要）：
  * **登录态不落盘明文 cookie**。持久化靠专用 Chrome profile，
    之后每条命令都通过 CDP 现取 cookie，所以不会出现 cookies.json 泄露。
  * 浏览器保持常驻：它就是"会话"。关掉窗口 = 结束会话（profile 还在，
    下次启动通常仍是登录态，但平台可能要求重新验证）。
  * 重复 login 不会刷新二维码：已登录直接返回，避免把用户已经扫好的登录踢掉。
  * **浏览器开着但已登出时，必须先把页面导航到登录页**——否则页面可能还停在
    搜索结果上，用户看不到登录入口，只能干等。
"""
from __future__ import annotations

import shutil

from ..adapters import browser, paths
from ..adapters.cdp import login_state, open_login_page
from ..adapters.goofish import LOGIN_URL
from ..adapters.scraper import wait_for_login
from ..contracts import ErrorCode, error, ok


def run_login(port: int, timeout: float = 180.0, no_wait: bool = False,
              reset: bool = False, headless: bool = False):
    alive = browser.port_alive(port)

    # --- reset：只在浏览器没开时允许清 profile，避免删掉正在用的目录 ---
    if reset:
        if alive:
            return error(
                code=ErrorCode.CDP_PORT_BUSY,
                message="端口 %d 上已有浏览器在运行，不能重置 profile。" % port,
                next_action="先关闭那个浏览器窗口，再重跑 `goofish-agent login --reset`",
            )
        target = paths.profile_dir()
        if target.exists():
            shutil.rmtree(target, ignore_errors=True)
        return ok(status="profile_reset",
                  data={"profile_dir": str(target)},
                  next_action="goofish-agent login")

    # --- 已经登录：直接返回，不动现场 ---
    if alive:
        try:
            st = login_state(port)
        except Exception:
            st = None
        if st and st["valid"]:
            return ok(status="already_logged_in",
                      data={"port": port, "cookie_count": st["cookie_count"],
                            "profile_dir": str(paths.profile_dir())},
                      message="已经登录，无需重复扫码",
                      next_action="goofish-agent search <关键词>")

    exe = browser.find_browser()
    if not exe:
        return error(code=ErrorCode.BROWSER_NOT_FOUND,
                     message="本机没有找到 Chrome / Edge",
                     next_action="安装 Chrome，或设置 GOOFISH_BROWSER_PATH")

    launched = False
    page_opened = False

    if not alive:
        try:
            browser.launch(port, paths.profile_dir(), LOGIN_URL, headless=headless)
            launched = True
        except Exception as exc:
            return error(code=ErrorCode.BROWSER_LAUNCH_FAILED,
                         message="启动浏览器失败: %s" % exc,
                         next_action="手动打开 Chrome，或用 GOOFISH_BROWSER_PATH 指定路径")
        if not browser.wait_port(port, timeout=25):
            return error(code=ErrorCode.CDP_NOT_RUNNING,
                         message="浏览器起来了但 CDP 端口没监听（可能端口被占用）",
                         next_action="换端口重试：`goofish-agent login --port 9223`")
        page_opened = True          # 启动时 URL 就是登录页
    else:
        # 浏览器已在运行但没有登录态：把当前标签页送到登录页
        page_opened = open_login_page(port, LOGIN_URL)

    if no_wait:
        return ok(status="browser_opened",
                  data={"port": port, "browser": exe, "launched": launched,
                        "login_page_opened": page_opened, "login_url": LOGIN_URL},
                  next_action="在打开的窗口里扫码登录，然后 `goofish-agent status`")

    st = wait_for_login(port, timeout=timeout)
    if not st:
        return error(code=ErrorCode.LOGIN_TIMEOUT,
                     message="等了 %.0f 秒仍未检测到登录（没有 unb / _m_h5_tk）" % timeout,
                     data={"login_page_opened": page_opened},
                     next_action="确认窗口里已完成扫码，然后重跑 `goofish-agent login`")

    return ok(status="logged_in",
              data={"port": port, "browser": exe, "launched": launched,
                    "login_page_opened": page_opened, "cookie_count": st["cookie_count"]},
              next_action="goofish-agent search <关键词>")


__all__ = ["run_login"]
