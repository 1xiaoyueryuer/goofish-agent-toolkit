"""analyze 的两种输入：run 产物 与 任意目录（后者让工具不绑死在 search 上）。"""
from __future__ import annotations

import json

from goofish_agent.application.analyze_service import run_analyze
from goofish_agent.application import run_service
from goofish_agent.adapters import paths


def _write_json(d, name, rows):
    p = d / ("%s.json" % name)
    p.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    return p


def test_input_dir_analyzes_any_json(isolated_env):
    d = isolated_env / "mydata"
    d.mkdir()
    _write_json(d, "简历优化", [
        {"title": "简历优化 一对一", "price": 12, "want": 100},
        {"title": "简历优化 加急", "price": 20, "want": 50},
        {"title": "简历优化 英文", "price": 30, "want": 10},
    ])

    res = run_analyze(input_dir=str(d))
    assert res.ok
    assert res.data["keywords"][0]["n"] == 3
    assert (d / "analysis.md").exists() and (d / "analysis.json").exists()


def test_input_dir_accepts_items_wrapper(isolated_env):
    d = isolated_env / "wrapped"
    d.mkdir()
    (d / "x.json").write_text(json.dumps({"items": [{"price": 50, "want": 7}]}),
                              encoding="utf-8")
    res = run_analyze(input_dir=str(d))
    assert res.ok and res.data["keywords"][0]["median"] == 50


def test_input_dir_empty_is_no_data(isolated_env):
    d = isolated_env / "empty"
    d.mkdir()
    res = run_analyze(input_dir=str(d))
    assert not res.ok
    assert res.error.code.value == "NO_DATA"


def test_input_dir_tolerates_bom(isolated_env):
    """PowerShell 的 UTF8 / 记事本另存都会带 BOM，必须能读。"""
    d = isolated_env / "bom"
    d.mkdir()
    p = d / "带BOM.json"
    p.write_text('[{"price": 15, "want": 3}]', encoding="utf-8-sig")
    assert p.read_bytes().startswith(b"\xef\xbb\xbf")
    res = run_analyze(input_dir=str(d))
    assert res.ok and res.data["keywords"][0]["median"] == 15


def test_input_not_a_dir_is_usage_error(isolated_env):
    res = run_analyze(input_dir=str(isolated_env / "nope"))
    assert not res.ok
    assert res.error.code.value == "USAGE"


def test_run_path_still_works(isolated_env):
    meta = run_service.create(["招聘"], pages=1, limit=5)
    rid = meta["run_id"]
    run_service.write_items(rid, "招聘", [
        {"title": "a", "price": 3, "want": 8},
        {"title": "b", "price": 10, "want": 9},
    ])
    res = run_analyze(run_id=rid)
    assert res.ok
    assert res.data["keywords"][0]["median"] == 6.5
    assert (paths.run_dir(rid) / "analysis.md").exists()
