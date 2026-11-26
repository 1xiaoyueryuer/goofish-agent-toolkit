"""goofish_agent.application.run_service — run 的创建 / 读取 / 落盘 / 日志。

一个 run = 一次行情采集任务，产物全部放在
    <output_root>/<run_id>/
        run.json          任务元数据与进度
        items/<kw>.json   每个关键词的原始商品列表
        analysis.md       分析报告（analyze 生成）
        analysis.json     分析结果（给下一步程序用）
        process/log.jsonl 过程日志（每行一个事件）
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from ..adapters import paths


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def create(keywords: list[str], *, pages: int, limit: int) -> dict:
    """新建 run 并返回元数据（已落盘）。"""
    run_id = paths.new_run_id()
    rdir = paths.ensure_dir(paths.run_dir(run_id))
    paths.ensure_dir(rdir / "items")
    paths.ensure_dir(rdir / "process")

    meta = {
        "run_id": run_id,
        "created_at": _now(),
        "updated_at": _now(),
        "status": "created",
        "keywords": list(keywords),
        "options": {"pages": pages, "limit": limit},
        "results": {},
        "out_dir": str(rdir),
    }
    save(run_id, meta)
    return meta


def run_path(run_id: str) -> Path:
    return paths.run_dir(run_id)


def exists(run_id: str) -> bool:
    return (run_path(run_id) / "run.json").exists()


def load(run_id: str) -> Optional[dict]:
    p = run_path(run_id) / "run.json"
    if not p.exists():
        return None
    with p.open(encoding="utf-8-sig") as fh:
        return json.load(fh)


def save(run_id: str, meta: dict) -> None:
    meta["updated_at"] = _now()
    p = run_path(run_id) / "run.json"
    paths.ensure_dir(p.parent)
    with p.open("w", encoding="utf-8") as fh:
        json.dump(meta, fh, ensure_ascii=False, indent=2)


def update(run_id: str, **fields) -> dict:
    meta = load(run_id) or {"run_id": run_id}
    meta.update(fields)
    save(run_id, meta)
    return meta


def write_items(run_id: str, keyword: str, items: list[dict]) -> Path:
    p = run_path(run_id) / "items" / ("%s.json" % _safe(keyword))
    with p.open("w", encoding="utf-8") as fh:
        json.dump(items, fh, ensure_ascii=False, indent=2)
    return p


def read_items(run_id: str, keyword: str) -> list[dict]:
    p = run_path(run_id) / "items" / ("%s.json" % _safe(keyword))
    if not p.exists():
        return []
    with p.open(encoding="utf-8-sig") as fh:
        return json.load(fh)


def all_keywords(run_id: str) -> list[str]:
    meta = load(run_id) or {}
    return list(meta.get("keywords") or [])


def log(run_id: str, event: str, **fields) -> None:
    p = run_path(run_id) / "process" / "log.jsonl"
    paths.ensure_dir(p.parent)
    payload = {"ts": _now(), "event": event}
    payload.update(fields)
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(payload, ensure_ascii=False) + "\n")


def _safe(name: str) -> str:
    """关键词 → 安全文件名（Windows 不允许 \\ / : * ? " < > |）。"""
    bad = '\\/:*?"<>|'
    out = "".join("_" if ch in bad else ch for ch in name).strip()
    return out or "keyword"


__all__ = [
    "create", "load", "save", "update", "exists", "run_path",
    "write_items", "read_items", "all_keywords", "log",
]
