"""路径与 run 目录：环境变量覆盖、run_id 形状、落盘/读回。"""
from __future__ import annotations

import json
import re

from goofish_agent.adapters import paths
from goofish_agent.application import run_service


def test_run_id_shape():
    rid = paths.new_run_id()
    assert re.match(r"^gf-\d{8}-\d{6}-[a-z0-9]{4}$", rid)


def test_env_overrides(isolated_env):
    assert str(paths.state_dir()).startswith(str(isolated_env))
    assert str(paths.output_root()).startswith(str(isolated_env))
    assert paths.profile_dir().name == "chrome-profile"


def test_run_create_and_roundtrip(isolated_env):
    meta = run_service.create(["简历优化"], pages=1, limit=30)
    rid = meta["run_id"]
    assert run_service.exists(rid)
    assert (paths.run_dir(rid) / "items").is_dir()

    run_service.write_items(rid, "简历优化", [{"item_id": "1", "price": 9.9}])
    assert run_service.read_items(rid, "简历优化")[0]["price"] == 9.9

    run_service.update(rid, status="collected")
    assert run_service.load(rid)["status"] == "collected"


def test_keyword_with_illegal_chars_becomes_safe_filename(isolated_env):
    meta = run_service.create(["a/b:c*"], pages=1, limit=5)
    rid = meta["run_id"]
    p = run_service.write_items(rid, "a/b:c*", [{"item_id": "1"}])
    assert p.name == "a_b_c_.json"


def test_log_is_jsonl(isolated_env):
    meta = run_service.create(["x"], pages=1, limit=1)
    rid = meta["run_id"]
    run_service.log(rid, "keyword_done", keyword="x", n=3)
    lines = (paths.run_dir(rid) / "process" / "log.jsonl").read_text(encoding="utf-8").splitlines()
    assert json.loads(lines[0])["event"] == "keyword_done"


def test_list_runs_only_complete_dirs(isolated_env):
    meta = run_service.create(["x"], pages=1, limit=1)
    (paths.output_root() / "junk-dir").mkdir(parents=True, exist_ok=True)
    runs = [d.name for d in paths.list_runs()]
    assert meta["run_id"] in runs
    assert "junk-dir" not in runs


def test_load_missing_run_returns_none(isolated_env):
    assert run_service.load("gf-nope") is None
