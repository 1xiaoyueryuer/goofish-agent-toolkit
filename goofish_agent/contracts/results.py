"""goofish_agent.contracts.results — 统一 CommandResult。

成功： {ok:true, command, status, run_id, data, next_action}
失败： {ok:false, command, run_id, error:{code,message,recoverable,next_action}}
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .errors import ErrorCode, ExitCode, UnifiedError, exit_code_for


@dataclass
class CommandResult:
    ok: bool
    status: str = ""
    run_id: Optional[str] = None
    data: dict = field(default_factory=dict)
    next_action: Optional[str] = None
    message: Optional[str] = None
    exit_code: ExitCode = ExitCode.OK
    error: Optional[UnifiedError] = None

    def to_dict(self, command: str) -> dict:
        if self.ok:
            payload: dict = {"ok": True, "command": command, "status": self.status}
            if self.run_id is not None:
                payload["run_id"] = self.run_id
            if self.data:
                payload["data"] = self.data
            if self.next_action is not None:
                payload["next_action"] = self.next_action
            if self.message is not None:
                payload["message"] = self.message
            return payload

        payload = {"ok": False, "command": command}
        if self.run_id is not None:
            payload["run_id"] = self.run_id
        err = (self.error.to_dict() if self.error
               else {"code": ErrorCode.INTERNAL.value, "message": self.message or "未知错误"})
        if self.next_action:
            err["next_action"] = self.next_action
        payload["error"] = err
        if self.data:
            payload["data"] = self.data
        return payload


def ok(*, status: str, data: dict | None = None, run_id: str | None = None,
       next_action: str | None = None, message: str | None = None) -> CommandResult:
    return CommandResult(ok=True, status=status, run_id=run_id, data=data or {},
                         next_action=next_action, message=message,
                         exit_code=ExitCode.OK)


def error(*, code: ErrorCode, message: str, run_id: str | None = None,
          next_action: str | None = None, data: dict | None = None,
          recoverable: bool = True) -> CommandResult:
    return CommandResult(
        ok=False,
        run_id=run_id,
        data=data or {},
        next_action=next_action,
        exit_code=exit_code_for(code),
        error=UnifiedError(code=code, message=message, recoverable=recoverable),
    )


__all__ = ["CommandResult", "ok", "error"]
