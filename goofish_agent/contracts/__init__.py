"""goofish_agent.contracts — 统一结果 / 退出码 / 错误对象。

与 boss-hr-agent-toolkit 同构：命令 handler 返回 CommandResult，
cli.py 负责 to_dict() + emit JSON + 退出码。
"""
from .errors import ExitCode, ErrorCode, UnifiedError
from .results import CommandResult, ok, error

__all__ = [
    "ExitCode", "ErrorCode", "UnifiedError",
    "CommandResult", "ok", "error",
]
