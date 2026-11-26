"""goofish_agent.adapters.paths — 所有路径约定的唯一来源。

两个设计决定（都是被环境逼出来的）：

1. **登录态不落盘明文 cookie。** 持久化靠专用 Chrome profile，
   cookie 每次运行时通过 CDP 现取现用。

2. **目录要能自己找落脚点。** 智能体经常在受限环境里跑（只允许写工作区），
   这时用户桌面是写不进去的。硬编码 `~/Desktop` 会让整个工具在第一步就死掉，
   而且报错信息对用户毫无意义。所以这里做"可写性回退"：
   环境变量 → 桌面 → 当前目录 → 系统临时目录，取第一个能写的。
   实际选中的路径会出现在每个命令的返回里，不需要猜。
"""
from __future__ import annotations

import os
import random
import string
import tempfile
from datetime import datetime
from pathlib import Path

APP_DIRNAME = "goofish-agent"

DEFAULT_CDP_PORT = int(os.environ.get("GOOFISH_CDP_PORT", "9222") or 9222)

# 探测结果缓存：key = (用途, 环境变量值)，避免一次命令里重复建探针文件。
_RESOLVED: dict[tuple[str, str], Path] = {}


def _writable(path: Path) -> bool:
    """真的写一个文件试试，别看 os.access —— 它在 Windows 上经常说谎。"""
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".write-probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return True
    except Exception:
        return False


def _pick(kind: str, env_value: str, candidates: list[Path]) -> Path:
    key = (kind, env_value)
    if key in _RESOLVED:
        return _RESOLVED[key]
    chosen = candidates[0]
    for cand in candidates:
        if _writable(cand):
            chosen = cand
            break
    _RESOLVED[key] = chosen
    return chosen


def _desktop() -> Path:
    d = Path.home() / "Desktop"
    return d if d.exists() else Path.home()


def output_root() -> Path:
    """行情输出根目录。

    顺序：GOOFISH_OUTPUT_DIR → ~/Desktop/goofish-output → ./goofish-output
         → <temp>/goofish-output
    """
    override = os.environ.get("GOOFISH_OUTPUT_DIR")
    if override:
        p = Path(os.path.expanduser(override))
        p.mkdir(parents=True, exist_ok=True)
        return p
    return _pick("out", "", [
        _desktop() / "goofish-output",
        Path.cwd() / "goofish-output",
        Path(tempfile.gettempdir()) / "goofish-output",
    ])


def state_dir() -> Path:
    """本机私有状态目录（浏览器 profile 等）。

    顺序：GOOFISH_STATE_DIR → %LOCALAPPDATA%\\goofish-agent → ~/.goofish-agent
         → ./goofish-state → <temp>/goofish-agent
    """
    override = os.environ.get("GOOFISH_STATE_DIR")
    if override:
        p = Path(os.path.expanduser(override))
        p.mkdir(parents=True, exist_ok=True)
        return p

    local = os.environ.get("LOCALAPPDATA")
    cands: list[Path] = []
    if local and os.name == "nt":
        cands.append(Path(local) / APP_DIRNAME)
    cands += [
        Path.home() / ("." + APP_DIRNAME),
        Path.cwd() / "goofish-state",
        Path(tempfile.gettempdir()) / APP_DIRNAME,
    ]
    return _pick("state", "", cands)


def profile_dir() -> Path:
    """专用 Chrome profile。登录态就存在这里，别手动删。"""
    override = os.environ.get("GOOFISH_PROFILE_DIR")
    if override:
        return Path(os.path.expanduser(override))
    return state_dir() / "chrome-profile"


def is_fallback_output() -> bool:
    """输出目录是否不是用户桌面（受限环境里会自动退回工作目录/临时目录）。"""
    return output_root() != _desktop() / "goofish-output"


def new_run_id() -> str:
    """run_id：时间可读 + 4 位随机后缀，避免同一秒并发冲突。"""
    suffix = "".join(random.choices(string.ascii_lowercase + string.digits, k=4))
    return "gf-%s-%s" % (datetime.now().strftime("%Y%m%d-%H%M%S"), suffix)


def run_dir(run_id: str) -> Path:
    return output_root() / run_id


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def list_runs() -> list[Path]:
    """按创建时间倒序列出已有 run（只看有 run.json 的目录）。"""
    root = output_root()
    if not root.exists():
        return []
    runs = [d for d in root.iterdir() if d.is_dir() and (d / "run.json").exists()]
    return sorted(runs, key=lambda d: d.stat().st_mtime, reverse=True)


def reset_cache() -> None:
    """测试用：清掉路径探测缓存。"""
    _RESOLVED.clear()


__all__ = [
    "DEFAULT_CDP_PORT", "state_dir", "profile_dir", "output_root",
    "new_run_id", "run_dir", "ensure_dir", "list_runs", "is_fallback_output",
    "reset_cache",
]
