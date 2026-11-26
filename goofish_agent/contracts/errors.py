"""goofish_agent.contracts.errors — 统一退出码 + 错误码。

退出码语义（给智能体判断"下一步该干什么"用，不只是给人看）：

   0  成功
   1  通用失败
   2  参数用法错误（argparse）
  30  CDP 端口没开 / 连不上（浏览器没启动）
  31  本机找不到 Chrome / Edge
  32  未登录（cookie 里没有 unb / _m_h5_tk）
  33  等待扫码登录超时
  34  抓取失败（页面结构变化 / 风控拦截）
  35  run_id 不存在
  36  没有可用数据（样本为 0）
  99  内部错误（兜底）

约定：`next_action` 永远是"用户可以照做的一条命令"，不是"再试一次"。
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, IntEnum
from typing import Optional


class ExitCode(IntEnum):
    OK = 0
    GENERIC = 1
    USAGE = 2
    CDP_NOT_RUNNING = 30
    BROWSER_NOT_FOUND = 31
    LOGIN_REQUIRED = 32
    LOGIN_TIMEOUT = 33
    SCRAPE_FAILED = 34
    RUN_NOT_FOUND = 35
    NO_DATA = 36
    INTERNAL = 99


class ErrorCode(str, Enum):
    """语义标签（比退出码更细，给人和智能体读）。"""

    CDP_NOT_RUNNING = "CDP_NOT_RUNNING"
    CDP_CONNECT_FAILED = "CDP_CONNECT_FAILED"
    CDP_PORT_BUSY = "CDP_PORT_BUSY"
    BROWSER_NOT_FOUND = "BROWSER_NOT_FOUND"
    BROWSER_LAUNCH_FAILED = "BROWSER_LAUNCH_FAILED"
    LOGIN_REQUIRED = "LOGIN_REQUIRED"
    LOGIN_TIMEOUT = "LOGIN_TIMEOUT"
    SCRAPE_FAILED = "SCRAPE_FAILED"
    RUN_NOT_FOUND = "RUN_NOT_FOUND"
    NO_DATA = "NO_DATA"
    USAGE = "USAGE"
    INTERNAL = "INTERNAL"


@dataclass(frozen=True)
class UnifiedError:
    code: ErrorCode
    message: str
    recoverable: Optional[bool] = None

    def to_dict(self) -> dict:
        out: dict = {"code": self.code.value, "message": self.message}
        if self.recoverable is not None:
            out["recoverable"] = self.recoverable
        return out


# 错误码 → 退出码（一一对应，便于智能体只看 exit code 也能分流）
_EXIT_BY_ERROR: dict[ErrorCode, ExitCode] = {
    ErrorCode.CDP_NOT_RUNNING: ExitCode.CDP_NOT_RUNNING,
    ErrorCode.CDP_CONNECT_FAILED: ExitCode.CDP_NOT_RUNNING,
    ErrorCode.CDP_PORT_BUSY: ExitCode.CDP_NOT_RUNNING,
    ErrorCode.BROWSER_NOT_FOUND: ExitCode.BROWSER_NOT_FOUND,
    ErrorCode.BROWSER_LAUNCH_FAILED: ExitCode.BROWSER_NOT_FOUND,
    ErrorCode.LOGIN_REQUIRED: ExitCode.LOGIN_REQUIRED,
    ErrorCode.LOGIN_TIMEOUT: ExitCode.LOGIN_TIMEOUT,
    ErrorCode.SCRAPE_FAILED: ExitCode.SCRAPE_FAILED,
    ErrorCode.RUN_NOT_FOUND: ExitCode.RUN_NOT_FOUND,
    ErrorCode.NO_DATA: ExitCode.NO_DATA,
    ErrorCode.USAGE: ExitCode.USAGE,
    ErrorCode.INTERNAL: ExitCode.INTERNAL,
}


def exit_code_for(err: ErrorCode) -> ExitCode:
    return _EXIT_BY_ERROR.get(err, ExitCode.INTERNAL)


__all__ = ["ExitCode", "ErrorCode", "UnifiedError", "exit_code_for"]
