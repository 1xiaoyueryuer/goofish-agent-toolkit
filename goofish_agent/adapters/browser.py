"""goofish_agent.adapters.browser — 浏览器发现 / 启动 / 端口探测。

为什么不用 Playwright：
  1. 本机的受限环境里 Playwright 拉不起来 Chrome（PermissionError WinError 5）；
  2. Playwright 每次新起进程 = 新指纹，闲鱼更容易弹验证；
  3. 我们需要的是"一个长期活着的、用户亲手扫码的浏览器"，CDP 就够了。

所以这里直接 subprocess 启动系统 Chrome，带 --remote-debugging-port，
之后所有命令复用同一个进程。
"""
from __future__ import annotations

import os
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Optional

CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
]


def find_browser() -> Optional[str]:
    """返回可用的 Chrome/Edge 可执行文件路径。"""
    override = os.environ.get("GOOFISH_BROWSER_PATH")
    if override and Path(override).exists():
        return override
    for cand in CANDIDATES:
        if cand and Path(cand).exists():
            return cand
    return None


def port_alive(port: int, timeout: float = 2.0) -> bool:
    """CDP HTTP 端点是否在监听（/json/version 能取到）。"""
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/json/version" % port,
                                    timeout=timeout) as resp:
            return resp.status == 200
    except (urllib.error.URLError, OSError):
        return False


def browser_info(port: int, timeout: float = 3.0) -> dict:
    """取 CDP 的版本信息（顺带证明连得上）。"""
    import json as _json
    with urllib.request.urlopen("http://127.0.0.1:%d/json/version" % port,
                                timeout=timeout) as resp:
        return _json.load(resp)


def launch(port: int, profile: Path, url: str = "https://www.goofish.com/login",
           headless: bool = False) -> subprocess.Popen:
    """启动专用 Chrome（独立 profile，不碰用户日常浏览器）。

    注意：只有 --headless 才加无头参数；默认有头，因为无头指纹更容易被风控。
    """
    exe = find_browser()
    if not exe:
        raise FileNotFoundError(
            "本机没有找到 Chrome / Edge。请安装 Chrome，或用 GOOFISH_BROWSER_PATH 指定路径。"
        )
    profile.mkdir(parents=True, exist_ok=True)

    args = [
        exe,
        "--remote-debugging-port=%d" % port,
        "--user-data-dir=%s" % profile,
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-features=Translate",
        "--start-maximized",
    ]
    if headless:
        args += ["--headless=new", "--window-size=1440,900"]
    args.append(url)

    # Windows 上 Chrome 会 fork 出真正的浏览器进程后立刻让启动器返回，
    # 所以这里不强求拿到长期存活的 Popen；端口探测才是可靠信号。
    return subprocess.Popen(args, close_fds=True)


def wait_port(port: int, timeout: float = 20.0, interval: float = 0.5) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if port_alive(port):
            return True
        time.sleep(interval)
    return False


def page_target(port: int) -> Optional[dict]:
    """取第一个 page 类型的调试目标（我们复用这个标签页）。"""
    import json as _json
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/json/list" % port,
                                    timeout=3) as resp:
            targets = _json.load(resp)
    except (urllib.error.URLError, OSError):
        return None
    pages = [t for t in targets if t.get("type") == "page"]
    return pages[0] if pages else None


__all__ = [
    "CANDIDATES", "find_browser", "port_alive", "browser_info",
    "launch", "wait_port", "page_target",
]
