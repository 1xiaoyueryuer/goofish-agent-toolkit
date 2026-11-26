"""goofish_agent.application.analyze_service — 把商品列表变成统计与判读。

这是工具箱里的一个**能力**，不是流程的一环。两种输入都接受：

    run_analyze()                     # 最近一个 run
    run_analyze(run_id="gf-...")      # 指定 run
    run_analyze(input_dir=r"D:\\data") # 任意目录里的 JSON（不要求是本工具抓的）

产出：
    analysis.json  给程序/智能体继续用
    analysis.md    给人看

判读规则在 domain/pricing.py；这里只负责取数、组织、排版。
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from ..adapters import paths
from ..contracts import ErrorCode, error, ok
from ..domain import pricing
from . import run_service


def _latest_run() -> str | None:
    runs = paths.list_runs()
    return runs[0].name if runs else None


def _load_dir(input_dir: Path) -> list[tuple[str, list[dict]]]:
    """从一个目录里读 <关键词>.json 或任意 *.json（元素是商品列表）。"""
    pairs: list[tuple[str, list[dict]]] = []
    for p in sorted(input_dir.glob("*.json")):
        if p.name in ("analysis.json", "run.json"):
            continue
        try:
            # utf-8-sig：PowerShell 的 UTF8 / 记事本另存都会带 BOM，
            # 用 utf-8 读会让 json.loads 直接抛 "Unexpected UTF-8 BOM"。
            data = json.loads(p.read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        # 支持三种形状：商品数组 / {"items":[...]} / {"keywords":{kw:[...]}}
        if isinstance(data, list):
            rows = data
            pairs.append((p.stem, rows))
        elif isinstance(data, dict):
            if isinstance(data.get("items"), list):
                pairs.append((p.stem, data["items"]))
            elif isinstance(data.get("keywords"), dict):
                for kw, rows in data["keywords"].items():
                    if isinstance(rows, list):
                        pairs.append((str(kw), rows))
    return pairs


def _build_blocks(pairs: list[tuple[str, list[dict]]]) -> list[dict]:
    blocks: list[dict] = []
    for kw, rows in pairs:
        rows = [r for r in rows if isinstance(r, dict)]
        if not rows:
            continue
        summary = pricing.summarize(rows)
        blocks.append({
            "keyword": kw,
            "summary": summary,
            "verdict": pricing.verdict(summary),
            "tokens": [{"token": t, "count": c} for t, c in pricing.top_tokens(rows, 10)],
            "top_want": [
                {"title": r.get("title", ""), "price": r.get("price"),
                 "want": r.get("want"), "item_id": r.get("item_id")}
                for r in pricing.top_by_want(rows, 5)
            ],
        })
    return blocks


def _emit(blocks: list[dict], rid: str, out_dir: Path):
    payload = {
        "run_id": rid,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "keywords": blocks,
    }
    paths.ensure_dir(out_dir)
    (out_dir / "analysis.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "analysis.md").write_text(_render_md(payload), encoding="utf-8")
    return payload


def run_analyze(run_id: str | None = None, input_dir: str | None = None):
    # ---- 路径 A：分析任意目录（不依赖 search 的产物）----
    if input_dir:
        d = Path(input_dir).expanduser()
        if not d.is_dir():
            return error(code=ErrorCode.USAGE,
                         message="--input 不是一个目录: %s" % d,
                         next_action="给一个含 *.json 商品列表的目录")
        blocks = _build_blocks(_load_dir(d))
        if not blocks:
            return error(code=ErrorCode.NO_DATA,
                         message="目录里没有可解析的商品列表: %s" % d,
                         next_action="确认 JSON 是 [{title, price, want, ...}] 形状")
        payload = _emit(blocks, d.name, d)
        return ok(status="analyzed", run_id=d.name,
                  data={"keywords": _brief(blocks),
                        "analysis_md": str(d / "analysis.md"),
                        "analysis_json": str(d / "analysis.json"),
                        "out_dir": str(d),
                        "input": str(d)},
                  next_action="打开 %s" % (d / "analysis.md"))

    # ---- 路径 B：分析一个 run ----
    rid = run_id or _latest_run()
    if not rid:
        return error(code=ErrorCode.RUN_NOT_FOUND,
                     message="还没有任何采集任务",
                     next_action="goofish-agent search <关键词>")
    meta = run_service.load(rid)
    if not meta:
        return error(code=ErrorCode.RUN_NOT_FOUND,
                     message="run %s 不存在" % rid,
                     next_action="goofish-agent runs  # 看看有哪些")

    pairs = [(kw, run_service.read_items(rid, kw)) for kw in (meta.get("keywords") or [])]
    blocks = _build_blocks(pairs)
    if not blocks:
        return error(code=ErrorCode.NO_DATA,
                     message="run %s 里没有任何商品数据" % rid,
                     run_id=rid,
                     next_action="重新采一次：goofish-agent search <关键词>")

    rdir = paths.run_dir(rid)
    _emit(blocks, rid, rdir)
    run_service.update(rid, status="analyzed")
    run_service.log(rid, "analyzed", keywords=len(blocks))

    return ok(status="analyzed", run_id=rid,
              data={"keywords": _brief(blocks),
                    "analysis_md": str(rdir / "analysis.md"),
                    "analysis_json": str(rdir / "analysis.json"),
                    "out_dir": str(rdir),
                    "output_root": str(paths.output_root())},
              next_action="打开 %s" % (rdir / "analysis.md"))


def _brief(blocks: list[dict]) -> list[dict]:
    return [{
        "keyword": b["keyword"],
        "n": b["summary"]["n"],
        "median": b["summary"]["median"],
        "p90": b["summary"]["p90"],
        "ge100_share": b["summary"]["ge100_share"],
        "want_median": b["summary"]["want_median"],
        "verdict": b["verdict"]["label"],
        "verdict_text": b["verdict"]["text"],
    } for b in blocks]


def _fmt(v, suffix: str = "") -> str:
    """数字 → 人看的字符串（千分位、不留小数）。"""
    if v is None:
        return "-"
    try:
        num = float(v)
    except (TypeError, ValueError):
        return str(v)
    if num >= 1000:
        return "{:,.0f}{}".format(num, suffix)
    return "{:.0f}{}".format(num, suffix)


def _render_md(payload: dict) -> str:
    lines: list[str] = []
    lines.append("# 闲鱼行情分析")
    lines.append("")
    lines.append("- 数据源：`%s`" % payload["run_id"])
    lines.append("- 生成时间：%s" % payload["generated_at"])
    lines.append("- 关键词数：%d" % len(payload["keywords"]))
    lines.append("- 总样本：%d" % sum(b["summary"]["n"] for b in payload["keywords"]))
    lines.append("")
    lines.append("> 判读阈值：中位价 <10 元视为无购买力；25–99 元为可定价区间；"
                 "≥100 元占比 >30% 视为存在高价裂缝；想要中位数 <5 视为需求偏弱。")
    lines.append("")

    lines.append("## 价格分位")
    lines.append("")
    lines.append("| 关键词 | 样本 | P25 | 中位 | P75 | P90 | 最高 | ≥100元占比 | 想要中位 | 判读 |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    for b in sorted(payload["keywords"], key=lambda x: -(x["summary"]["median"] or 0)):
        s = b["summary"]
        lines.append("| {kw} | {n} | {p25} | {med} | {p75} | {p90} | {mx} | {g100} | {wm} | {vd} |".format(
            kw=b["keyword"], n=s["n"],
            p25=_fmt(s["p25"]), med=_fmt(s["median"]), p75=_fmt(s["p75"]),
            p90=_fmt(s["p90"]), mx=_fmt(s["max"]),
            g100="-" if s["ge100_share"] is None else "%.0f%%" % (s["ge100_share"] * 100),
            wm=_fmt(s["want_median"]),
            vd=b["verdict"]["text"],
        ))
    lines.append("")

    lines.append("## 判读明细")
    lines.append("")
    for b in payload["keywords"]:
        lines.append("### %s — %s" % (b["keyword"], b["verdict"]["text"]))
        lines.append("")
        lines.append("依据：%s" % "、".join(b["verdict"]["reason"]))
        lines.append("")
        if b["top_want"]:
            lines.append("想要数最高的商品（这是「什么形态卖得动」的最强信号）：")
            lines.append("")
            lines.append("| 想要 | 价格 | 标题 |")
            lines.append("|---|---|---|")
            for r in b["top_want"]:
                title = (r["title"] or "").replace("|", "/")[:52]
                lines.append("| %s | %s | %s |" % (_fmt(r["want"]) if r["want"] else "-",
                                                   _fmt(r["price"]), title))
            lines.append("")
        if b["tokens"]:
            lines.append("标题高频词（可直接抄进标题）：%s" %
                         " · ".join("%s(%d)" % (t["token"], t["count"]) for t in b["tokens"]))
            lines.append("")

    return "\n".join(lines) + "\n"


__all__ = ["run_analyze"]
